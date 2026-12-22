"""Challenge card generator.

A card of level ``n`` asks the player to place ``n`` pieces. To build one:

1. draw a random tiling of a 5 x ``width`` board (randomised backtracking);
2. keep ``width - n`` of its pieces as the pre-placed pieces of the card;
3. the pool is exactly the remaining pieces (or, with ``free_pool``, every piece not placed);
4. count the completions with the fastest solver and keep the card if the solution
   is unique (or at least exists, with ``allow_multiple``); otherwise try again.

Every card gets its own seed: generating with that seed and ``count=1`` gives the
same card back, whatever solver is used to measure it.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .cards import Card
from .compiled import compile_problem
from .pieces import HEIGHT, MAX_WIDTH, unbit
from .problem import Placement, Problem
from .solvers import REGISTRY, Solver, get_solver
from .solvers.py_bitmask import regions_ok

MIN_LEVEL = 3
MAX_LEVEL = 10
DEFAULT_MAX_ATTEMPTS = 200
FAST_SOLVERS = ("rust-bitmask-prune", "numba-bitmask-prune", "bitmask-prune")
CARD_EFFORT_UNIT = "placements"  # the effort of a card is a number of placements tried


class GenerationError(RuntimeError):
    """No card matching the constraints was found within the allowed attempts."""


@dataclass(frozen=True)
class GeneratedCard:
    card: Card
    level: int
    seed: int
    solutions: int  # number of completions (1 unless allow_multiple)
    nodes: int  # placements tried by the measuring solver (prune variant, all solutions)
    attempts: int  # tries needed to find this card
    solver: str

    @property
    def problem(self) -> Problem:
        return self.card.problem

    def comments(self) -> list[str]:
        pool = "libre" if self.problem.allowed is None else "exacte"
        return [
            f"niveau {self.level} ({self.level} pièces à placer), plateau 5x{self.problem.width}, réserve {pool}",
            f"graine {self.seed}, {self.solutions} solution(s), effort {self.nodes} placements essayés ({self.solver})",
        ]

    def to_text(self) -> str:
        return format_card(self.card, self.comments())


def fastest_solver() -> Solver:
    """Fastest available solver; all candidates run the same pruned search (same node counts)."""
    for name in FAST_SOLVERS:
        if name in REGISTRY and REGISTRY[name].available()[0]:
            return get_solver(name)
    raise RuntimeError("no solver available for generation")  # pragma: no cover


def format_card(card: Card, comments: list[str] | tuple[str, ...] = ()) -> str:
    """Text form of a card, readable back by ``parse_card``."""
    pb = card.problem
    grid = [["."] * pb.width for _ in range(HEIGHT)]
    for p in pb.fixed:
        for b in p.cells:
            r, c = unbit(b)
            grid[r][c] = p.piece
    lines = [f"# {line}" for line in comments]
    lines.append(f"name: {card.name.replace('#', '')}")
    if pb.allowed is not None:
        lines.append(f"use: {''.join(sorted(pb.allowed))}")
    lines += [" ".join(row) for row in grid]
    return "\n".join(lines) + "\n"


def format_cards(cards: list[Card], comments: list[list[str]] | None = None) -> str:
    comments = comments or [[] for _ in cards]
    return "---\n".join(format_card(c, com) for c, com in zip(cards, comments))


def random_tiling(width: int, rng: random.Random) -> tuple[Placement, ...]:
    """A random tiling of the free 5 x width board (randomised pruned backtracking)."""
    cp = compile_problem(Problem(width))
    masks = [int(m) for m in cp.masks]
    pbits = [1 << int(p) for p in cp.pids]
    offsets = [int(o) for o in cp.offsets]
    order = []
    for cell in range(cp.ncells):
        candidates = list(range(offsets[cell], offsets[cell + 1]))
        rng.shuffle(candidates)
        order.append(candidates)
    full, nr0, nr4 = cp.full, cp.not_row0, cp.not_row4
    chosen: list[int] = []

    def dfs(occ: int, used: int, cell: int) -> bool:
        while occ >> cell & 1:
            cell += 1
        for i in order[cell]:
            m, pb = masks[i], pbits[i]
            if m & occ or used & pb:
                continue
            chosen.append(i)
            nocc = occ | m
            if nocc == full:
                return True
            if regions_ok(full & ~nocc, nr0, nr4) and dfs(nocc, used | pb, cell + 1):
                return True
            chosen.pop()
        return False

    if not dfs(0, 0, 0):  # pragma: no cover - every width 1..12 except 1 and 2 has tilings
        raise GenerationError(f"no tiling of a 5x{width} board")
    return tuple(cp.placements[i] for i in chosen)


def _check_solver(solver: Solver) -> None:
    if solver.effort_unit != CARD_EFFORT_UNIT:
        raise ValueError(
            f"solver {solver.name!r} counts its effort in {solver.effort_unit}; "
            f"the effort of a card is measured in {CARD_EFFORT_UNIT}"
        )


def _check_args(level: int, width: int | None, allow_multiple: bool) -> None:
    if not MIN_LEVEL <= level <= MAX_LEVEL:
        raise ValueError(f"level must be in {MIN_LEVEL}..{MAX_LEVEL}, got {level}")
    if width is not None:
        if not level <= width <= MAX_WIDTH:
            raise ValueError(f"width must be in {level}..{MAX_WIDTH} for level {level}, got {width}")
        if width == level and not allow_multiple:
            raise ValueError(
                "a card without any pre-placed piece never has a unique solution "
                "(board symmetries): use a larger width or allow multiple solutions"
            )


def generate_card(
    level: int,
    width: int | None = None,
    *,
    seed: int,
    free_pool: bool = False,
    allow_multiple: bool = False,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    solver: Solver | None = None,
    name: str | None = None,
) -> GeneratedCard:
    """Generate one card; deterministic for a given seed and arguments."""
    _check_args(level, width, allow_multiple)
    solver = solver or fastest_solver()
    _check_solver(solver)
    rng = random.Random(seed)
    for attempt in range(1, max_attempts + 1):
        w = width if width is not None else rng.randint(level + 1, MAX_WIDTH)
        tiling = random_tiling(w, rng)
        fixed = tuple(sorted(rng.sample(tiling, w - level), key=lambda p: p.piece))
        fixed_names = {p.piece for p in fixed}
        rest = frozenset(p.piece for p in tiling) - fixed_names
        problem = Problem(w, fixed, None if free_pool else rest)
        res = solver.solve(problem, limit=None, keep=0)
        if res.count == 1 or (allow_multiple and res.count >= 1):
            card = Card(name or f"Niveau {level} - graine {seed}", problem)
            return GeneratedCard(card, level, seed, res.count, res.nodes, attempt, solver.name)
    raise GenerationError(
        f"no card found in {max_attempts} attempts (level {level}, width {width or 'random'}); "
        "try another width, another seed or allow multiple solutions"
    )


def generate_cards(
    level: int,
    count: int = 1,
    width: int | None = None,
    *,
    seed: int | None = None,
    free_pool: bool = False,
    allow_multiple: bool = False,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    solver: Solver | None = None,
) -> list[GeneratedCard]:
    """Generate ``count`` cards. With ``count=1`` the card seed is ``seed`` itself."""
    _check_args(level, width, allow_multiple)
    if count < 1:
        raise ValueError(f"count must be at least 1, got {count}")
    if seed is None:
        seed = random.SystemRandom().randrange(2**31)
    master = random.Random(seed)
    seeds = [seed] if count == 1 else [master.randrange(2**31) for _ in range(count)]
    solver = solver or fastest_solver()
    _check_solver(solver)
    return [
        generate_card(
            level, width, seed=s, free_pool=free_pool, allow_multiple=allow_multiple,
            max_attempts=max_attempts, solver=solver,
        )
        for s in seeds
    ]
