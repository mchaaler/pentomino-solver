"""Common part of the Rust solvers (PyO3 extension ``pentomino_rs``, built from rust/ by
`uv sync --group rust`): availability, call of the kernel, conversion of its result.

Until the extension is installed, these solvers show up as unavailable.
"""

from __future__ import annotations

from abc import abstractmethod
from time import perf_counter
from typing import ClassVar

from ..compiled import Compiled, compile_problem
from ..problem import Problem
from .base import SolveResult, Solver

try:
    import pentomino_rs  # type: ignore[import-not-found]
except ImportError:
    pentomino_rs = None


class RustSolver(Solver):
    kind = "rust"
    function: ClassVar[str]  # function of the extension called by ``_kernel``

    @classmethod
    def available(cls):
        # an extension built before the function was added does not have it
        return (hasattr(pentomino_rs, cls.function), "extension Rust non construite (uv sync --group rust)")

    @abstractmethod
    def _args(self, cp: Compiled) -> tuple:
        """Arguments of the function that describe the problem, before (limit, keep, max_nodes)."""

    def _call(self, cp: Compiled, limit: int, keep: int, max_nodes: int) -> tuple:
        """Run the kernel (0 = no limit, no cap); return (count, nodes, stop, solutions, extra)."""
        return *getattr(pentomino_rs, self.function)(*self._args(cp), limit, keep, max_nodes), {}

    def solve(self, problem: Problem, limit=1, keep=1, max_nodes=None, trace=None) -> SolveResult:
        self._check_trace(trace)
        cp = compile_problem(problem)
        t0 = perf_counter()
        count, nodes, stop, sols, extra = self._call(
            cp, 0 if limit is None else limit, keep, 0 if max_nodes is None else max_nodes,
        )
        dt = perf_counter() - t0
        return SolveResult(
            self.name, count, [cp.to_solution(s) for s in sols], nodes, dt,
            exhausted=(stop == 0), extra=extra,
        )
