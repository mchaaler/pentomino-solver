from pathlib import Path

import pytest

from pentomino_solver import Problem, get_solver, load_cards, parse_card
from pentomino_solver.pieces import ORIENTATIONS
from pentomino_solver.solvers import REGISTRY
from pentomino_solver.solvers.base import EFFORT_UNITS

AVAILABLE = [n for n, c in REGISTRY.items() if c.available()[0]]
CARDS = Path(__file__).parent.parent / "cards" / "exemples.txt"


def test_orientation_counts():
    expected = dict(F=8, I=2, L=8, N=8, P=8, T=4, U=4, V=4, W=4, X=1, Y=8, Z=4)
    assert {k: len(v) for k, v in ORIENTATIONS.items()} == expected
    assert sum(expected.values()) == 63  # "fixed" pentominoes


def check_solution(problem, sol):
    cells = [b for p in sol for b in p.cells]
    assert len(cells) == len(set(cells)) == problem.cells  # exact cover
    assert len({p.piece for p in sol}) == problem.width  # distinct pieces
    for f in problem.fixed:
        assert f in sol


@pytest.mark.parametrize("name", AVAILABLE)
def test_first_solution_is_valid(name):
    pb = Problem(5)
    r = get_solver(name).solve(pb, limit=1, keep=1)
    assert r.count == 1
    check_solution(pb, r.solutions[0])


@pytest.mark.parametrize("width", [3, 4])
def test_all_solvers_agree_free_board(width):
    counts = {n: get_solver(n).solve(Problem(width), limit=None).count for n in AVAILABLE}
    assert len(set(counts.values())) == 1, counts
    assert next(iter(counts.values())) > 0


def test_all_solvers_agree_on_cards():
    for card in load_cards(CARDS)[:2]:
        counts = {}
        for n in AVAILABLE:
            if n == "naive" and card.problem.width > 6:
                continue
            r = get_solver(n).solve(card.problem, limit=None, keep=3)
            counts[n] = r.count
            for sol in r.solutions:
                check_solution(card.problem, sol)
        assert len(set(counts.values())) == 1, (card.name, counts)


@pytest.mark.parametrize("name", list(REGISTRY))
def test_every_solver_declares_a_known_effort_unit(name):
    assert REGISTRY[name].effort_unit in EFFORT_UNITS


def test_backtracking_solvers_count_placements():
    # tree searches (backtracking, and memo's cached search) count placements tried: comparable efforts
    for name in ("naive", "bitmask", "bitmask-prune", "bitmask-mrv", "dlx", "memo",
                 "numba-bitmask", "numba-bitmask-prune", "rust-bitmask", "rust-bitmask-prune", "rust-memo",
                 "numba-bitmask-mrv", "numba-dlx", "numba-memo", "rust-bitmask-mrv", "rust-dlx"):
        assert REGISTRY[name].effort_unit == "placements"


def test_cli_shows_the_effort_unit():
    from click.testing import CliRunner

    from pentomino_solver.cli import main

    listing = CliRunner().invoke(main, ["solvers"]).output.splitlines()
    for name, cls in REGISTRY.items():
        (line,) = [s for s in listing if s[3:].split()[0] == name]
        assert EFFORT_UNITS[cls.effort_unit] in line
    bench = CliRunner().invoke(main, ["bench", "-w", "3", "-s", "bitmask,dlx"]).output
    assert "unité" in bench and bench.count("placements essayés") == 2


def test_invalid_card_shape():
    with pytest.raises(ValueError):
        parse_card("F F F . .\n. . . . .\n. . . . .\n. . . . .\n. . . . .")


def test_unsolvable_card():
    # an isolated cell in a corner surrounded by pieces: no solution
    card = parse_card("name: x\n. X . . .\nX X X . .\n. X . . .\n. . . . .\n. . . . .")
    assert get_solver("bitmask-prune").solve(card.problem, limit=None).count == 0


def test_pool_restriction():
    pb = Problem(3, allowed=frozenset("ILP"))
    for n in AVAILABLE:
        r = get_solver(n).solve(pb, limit=None, keep=1)
        for sol in r.solutions:
            assert {p.piece for p in sol} <= {"I", "L", "P"}


def test_max_nodes_cap():
    r = get_solver("bitmask").solve(Problem(8), limit=None, max_nodes=1000)
    assert not r.exhausted and r.nodes <= 1000


@pytest.mark.slow
def test_full_rectangle_5x12():
    """The 12 pentominoes tile 5x12 in 1010 ways (4040 counting rotations/reflections)."""
    r = get_solver("numba-bitmask-prune").solve(Problem(12), limit=None, keep=0)
    assert r.count == 4040


def test_memo_counts_the_full_rectangle_5x12():
    """Memoization shares the sub-problems: the 5x12 count stays fast in pure Python."""
    r = get_solver("memo").solve(Problem(12), limit=None, keep=0)
    assert (r.count, r.exhausted) == (4040, True)


def test_memo_respects_the_limit():
    memo = get_solver("memo")
    r = memo.solve(Problem(6), limit=10, keep=0)
    assert (r.count, r.exhausted) == (10, False)
    r = memo.solve(Problem(6), limit=10_000, keep=0)
    assert (r.count, r.exhausted) == (2164, True)  # 5x6 free board: 2164 tilings


def test_memo_keeps_valid_distinct_solutions():
    pb = Problem(6)
    r = get_solver("memo").solve(pb, limit=None, keep=200)
    assert len(r.solutions) == 200
    assert len({frozenset(s) for s in r.solutions}) == 200
    for sol in r.solutions:
        check_solution(pb, sol)
    # the cache rebuilds the solutions it skipped: same order as the plain enumeration
    assert r.solutions == get_solver("bitmask").solve(pb, limit=None, keep=200).solutions


def test_memo_keeps_solutions_on_a_card():
    card = load_cards(CARDS)[0]
    r = get_solver("memo").solve(card.problem, limit=None, keep=5)
    assert r.solutions
    for sol in r.solutions:
        check_solution(card.problem, sol)


def test_memo_effort_cap_never_caches_a_partial_count():
    # the cache lives for one call: this checks the observable contract (a capped count is a
    # lower bound, a later full run is exact), not the inner rule that interrupted states are skipped
    memo = get_solver("memo")
    r = memo.solve(Problem(6), limit=None, keep=0, max_nodes=5000)
    assert not r.exhausted and r.nodes <= 5000 and r.count < 2164
    r = memo.solve(Problem(6), limit=None, keep=0)
    assert (r.count, r.exhausted) == (2164, True)


COMPILED_MEMO = [n for n in ("numba-memo", "rust-memo") if n in AVAILABLE]


@pytest.mark.parametrize("name", COMPILED_MEMO)
@pytest.mark.parametrize("options", [
    {"limit": None, "keep": 0},
    {"limit": None, "keep": 200},
    {"limit": 1, "keep": 1},
    {"limit": 10, "keep": 50},
    {"limit": 500, "keep": 3},  # reached in the middle of the search, possibly through the cache
    {"limit": None, "keep": 20, "max_nodes": 5000},
    {"limit": 300, "keep": 20, "max_nodes": 20_000},
])
def test_compiled_memo_mirrors_memo(name, options):
    """Same search on both sides: count, effort, cache statistics and kept solutions are identical."""
    problems = [Problem(6), Problem(7), Problem(5, allowed=frozenset("FILPTVY"))]
    problems += [card.problem for card in load_cards(CARDS)]
    for pb in problems:
        a, b = (get_solver(n).solve(pb, **options) for n in ("memo", name))
        assert (a.count, a.nodes, a.exhausted, a.extra) == (b.count, b.nodes, b.exhausted, b.extra)
        assert a.solutions == b.solutions


@pytest.mark.parametrize("name", COMPILED_MEMO)
def test_compiled_memo_counts_the_full_rectangle_5x12(name):
    r = get_solver(name).solve(Problem(12), limit=None, keep=0)
    assert (r.count, r.exhausted) == (4040, True)
    assert (r.nodes, r.extra["states"]) == (1_172_902, 800_323)  # same effort as memo


@pytest.mark.parametrize("options", [
    {"limit": None, "keep": 100},
    {"limit": 1, "keep": 1},
    {"limit": 300, "keep": 20},
    {"limit": None, "keep": 20, "max_nodes": 3000},
])
@pytest.mark.parametrize("name", ["bitmask-mrv", "dlx"])
def test_compiled_kernels_walk_the_same_tree_as_python(name, options):
    problems = [Problem(1), Problem(5), Problem(5, allowed=frozenset("FILPTVY"))]
    problems += [card.problem for card in load_cards(CARDS)]
    for pb in problems:
        a = get_solver(name).solve(pb, **options)
        for engine in ("numba", "rust"):
            if f"{engine}-{name}" not in AVAILABLE:
                continue
            b = get_solver(f"{engine}-{name}").solve(pb, **options)
            assert (a.count, a.nodes, a.exhausted) == (b.count, b.nodes, b.exhausted), engine
            assert a.solutions == b.solutions, engine


def test_fixed_piece_must_have_its_shape():
    from pentomino_solver import Placement
    with pytest.raises(ValueError):
        Problem(5, fixed=(Placement("F", (0, 1, 2, 3, 4)),))  # an I labelled F
    Problem(5, fixed=(Placement("I", (0, 1, 2, 3, 4)),))
