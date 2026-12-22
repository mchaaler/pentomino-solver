"""Answer Set Programming: the problem written as a logic program, solved by clingo.

The rules live in ``pentomino.lp`` (shipped with the package); this module only turns the
compiled placements into facts and reads the models back: each answer set is one solution.

Contract of ``solve``:

- ``nodes`` counts clingo's choices (decisions of its search), unit ``choices``; clingo's other
  statistics (conflicts, restarts, size of the ground program, grounding time) go to ``extra``;
- ``limit`` is the number of models asked for, ``keep`` is applied in the model callback;
- ``max_nodes`` has no native clingo option: a propagator counts the decisions and interrupts the
  search at the cap, so ``nodes`` never exceeds it.

clingo is an optional dependency (``uv sync --group asp``); without it the solver is unavailable.
"""

from __future__ import annotations

from importlib.resources import files
from time import perf_counter

from ..compiled import Compiled, compile_problem
from ..problem import Problem
from .base import SolveResult, Solver, register

try:
    import clingo

    HAVE_CLINGO = True
except ImportError:
    HAVE_CLINGO = False

# clingo's default single thread keeps the search deterministic; "crafty" suits crafted
# combinatorial problems, and the domain heuristic enables the #heuristic hint of the program.
OPTIONS = ["--configuration=crafty", "--heuristic=Domain"]


def program() -> str:
    """The rules of the logic program (pentomino.lp, read from the installed package)."""
    return files(__package__).joinpath("pentomino.lp").read_text(encoding="utf-8")


def facts(cp: Compiled) -> str:
    """The facts describing the problem: free cells, pool pieces and placements."""
    free = cp.full & ~cp.init_occ
    out = [f"cell({b})." for b in range(cp.ncells) if free >> b & 1]
    out += [f"pool({k.lower()})." for k in cp.problem.pool]
    for i, pl in enumerate(cp.placements):
        out.append(f"placement({i},{pl.piece.lower()}). low({i},{pl.cells[0]}).")
        out.append(" ".join(f"covers({i},{b})." for b in pl.cells))
    return "\n".join(out)


class _DecisionCap:
    """Propagator that counts clingo's decisions and interrupts the search at the cap."""

    def __init__(self, control, cap: int):
        self.control, self.cap, self.decisions = control, cap, 0

    def decide(self, thread_id, assignment, fallback):
        self.decisions += 1
        if self.decisions >= self.cap:
            self.control.interrupt()  # takes effect right after this decision
        return fallback  # keep clingo's own choice


@register
class AspSolver(Solver):
    name = "asp"
    description = "Programme logique (Answer Set Programming) résolu par clingo"
    kind = "clingo"
    supports_trace = False
    effort_unit = "choices"

    @classmethod
    def available(cls):
        return (HAVE_CLINGO, "clingo non installé (uv sync --group asp)")

    def solve(self, problem: Problem, limit=1, keep=1, max_nodes=None, trace=None) -> SolveResult:
        self._check_trace(trace)
        cp = compile_problem(problem)
        t0 = perf_counter()
        ctl = clingo.Control([str(limit or 0), *OPTIONS])  # 0 models = all of them
        ctl.add("base", [], facts(cp) + "\n" + program())
        ctl.ground([("base", [])])
        ground_seconds = perf_counter() - t0
        if max_nodes is not None:
            ctl.register_propagator(_DecisionCap(ctl, max_nodes))
            if max_nodes <= 0:
                ctl.interrupt()  # interrupts the coming solve call before any decision
        count, saved = 0, []
        with ctl.solve(yield_=True) as handle:
            for model in handle:
                count += 1
                if len(saved) < keep:
                    saved.append([s.arguments[0].number for s in model.symbols(shown=True)])
            result = handle.get()
        dt = perf_counter() - t0
        stats = ctl.statistics
        search = stats["solving"]["solvers"]
        return SolveResult(
            self.name, count, [cp.to_solution(s) for s in saved], int(search["choices"]), dt,
            exhausted=result.exhausted and not result.interrupted,
            extra={
                "conflicts": int(search["conflicts"]),
                "restarts": int(search["restarts"]),
                "atoms": int(stats["problem"]["lp"]["atoms"]),
                "rules": int(stats["problem"]["lp"]["rules"]),
                "ground_seconds": ground_seconds,
            },
        )
