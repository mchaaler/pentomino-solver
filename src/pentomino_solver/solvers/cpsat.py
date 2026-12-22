"""Constraint programming: the problem described as a CP-SAT model, solved by OR-Tools.

The model has one Boolean variable per compiled placement, "exactly one" placement over each free
cell and "at most one" placement per pool piece. The search is left to CP-SAT; the only hint it
gets is the order of the decisions (see ``_build_model``).

Contract of ``solve``:

- ``nodes`` counts CP-SAT's branches (decisions of its search, those of its initial probing
  included), unit ``branches``; its other statistics go to ``extra``;
- ``limit`` and ``keep`` are applied in the solution callback;
- ``max_nodes`` is approximate, because CP-SAT has no limit on branches: the callback checks the
  cap at each solution, and ``max_number_of_conflicts`` bounds the search between two solutions.
  ``nodes`` can therefore exceed the cap; ``exhausted`` stays reliable.

OR-Tools is an optional dependency (``uv sync --group cpsat``); without it the solver is unavailable.
"""

from __future__ import annotations

from time import perf_counter

from ..compiled import Compiled, compile_problem
from ..problem import Problem
from .base import SolveResult, Solver, register

try:
    from ortools.sat.python import cp_model

    HAVE_ORTOOLS = True
except ImportError:
    HAVE_ORTOOLS = False


def _build_model(cp: Compiled):
    """The CP-SAT model and its variables, one per compiled placement (same index)."""
    model = cp_model.CpModel()
    x = [model.new_bool_var(f"place_{i}") for i in range(len(cp.placements))]
    covering = {b: [] for b in range(cp.ncells) if not cp.init_occ >> b & 1}
    of_piece = {piece: [] for piece in cp.problem.pool}
    for var, pl in zip(x, cp.placements):
        of_piece[pl.piece].append(var)
        for b in pl.cells:
            covering[b].append(var)
    for candidates in covering.values():
        model.add_exactly_one(candidates)
    for candidates in of_piece.values():
        model.add_at_most_one(candidates)
    # Placements are sorted by lowest cell: deciding first to place the first undecided one fills
    # the board from the first cells on, as the backtracking solvers do. It changes the speed only.
    model.add_decision_strategy(x, cp_model.CHOOSE_FIRST, cp_model.SELECT_MAX_VALUE)
    return model, x


def _build_solver(max_nodes: int | None):
    solver = cp_model.CpSolver()
    params = solver.parameters
    # Exact enumeration: a single worker (several find the same solution more than once) and a
    # presolve that removes no feasible solution.
    params.enumerate_all_solutions = True
    params.keep_all_feasible_solutions_in_presolve = True
    params.num_workers = 1
    params.search_branching = cp_model.FIXED_SEARCH  # follow the decision strategy of the model
    if max_nodes is not None:
        params.max_number_of_conflicts = max_nodes  # counted anew after each solution
    return solver


def _collector(x, limit: int | None, keep: int, max_nodes: int | None):
    """Solution callback that counts, keeps the first solutions and stops at the limits."""

    class Collector(cp_model.CpSolverSolutionCallback):
        def __init__(self):
            super().__init__()
            self.count, self.saved = 0, []

        def on_solution_callback(self):
            self.count += 1
            if len(self.saved) < keep:
                self.saved.append([i for i, var in enumerate(x) if self.boolean_value(var)])
            if self.count == limit or (max_nodes is not None and self.num_branches >= max_nodes):
                self.stop_search()

    return Collector()


@register
class CpSatSolver(Solver):
    name = "cpsat"
    description = "Modèle de contraintes résolu par CP-SAT (OR-Tools)"
    kind = "ortools"
    supports_trace = False
    effort_unit = "branches"

    @classmethod
    def available(cls):
        return (HAVE_ORTOOLS, "OR-Tools non installé (uv sync --group cpsat)")

    def solve(self, problem: Problem, limit=1, keep=1, max_nodes=None, trace=None) -> SolveResult:
        self._check_trace(trace)
        cp = compile_problem(problem)
        if max_nodes is not None and max_nodes <= 0:
            return SolveResult(self.name, 0, [], 0, 0.0, exhausted=False)
        t0 = perf_counter()
        model, x = _build_model(cp)
        build_seconds = perf_counter() - t0
        cp_solver = _build_solver(max_nodes)
        found = _collector(x, limit, keep, max_nodes)
        status = cp_solver.solve(model, found)
        dt = perf_counter() - t0
        return SolveResult(
            self.name, found.count, [cp.to_solution(s) for s in found.saved], cp_solver.num_branches, dt,
            exhausted=status in (cp_model.OPTIMAL, cp_model.INFEASIBLE),
            extra={
                "conflicts": cp_solver.num_conflicts,
                "restarts": cp_solver.response_proto.num_restarts,
                "propagations": cp_solver.num_binary_propagations,
                "build_seconds": build_seconds,
                "solver_seconds": cp_solver.wall_time,
            },
        )
