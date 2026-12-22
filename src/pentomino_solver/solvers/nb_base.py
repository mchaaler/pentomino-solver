"""Common part of the Numba solvers: availability, call of the kernel, conversion of its result."""

from __future__ import annotations

from abc import abstractmethod
from time import perf_counter
from typing import ClassVar

import numpy as np

from ..compiled import Compiled, compile_problem
from ..problem import Problem
from .base import SolveResult, Solver

try:
    import numba  # noqa: F401

    HAVE_NUMBA = True
except ImportError:  # pragma: no cover
    HAVE_NUMBA = False


class NumbaSolver(Solver):
    kind = "numba"
    extra_names: ClassVar[tuple[str, ...]] = ()  # statistics returned by the kernel after ``stop``

    @classmethod
    def available(cls):
        return (HAVE_NUMBA, "numba n'est pas installé")

    @abstractmethod
    def _kernel(self, cp: Compiled, limit: int, keep: int, max_nodes: int, out: np.ndarray) -> tuple:
        """Run the kernel (0 = no limit, no cap); return (count, nodes, stop, *extra).

        stop: 0 exhaustive, 1 limit, 2 cap. Each row of ``out`` receives a solution (placement
        indices, ended by -1).
        """

    def solve(self, problem: Problem, limit=1, keep=1, max_nodes=None, trace=None) -> SolveResult:
        self._check_trace(trace)
        cp = compile_problem(problem)
        out = np.full((max(keep, 1), 16), -1, dtype=np.int64)
        t0 = perf_counter()
        count, nodes, stop, *extra = self._kernel(
            cp, 0 if limit is None else limit, keep, 0 if max_nodes is None else max_nodes, out,
        )
        dt = perf_counter() - t0
        sols = []
        for row in out[: min(keep, count)]:
            idx = [int(x) for x in row if x >= 0]
            sols.append(cp.to_solution(idx))
        return SolveResult(
            self.name, int(count), sols, int(nodes), dt, exhausted=(stop == 0),
            extra={name: int(x) for name, x in zip(self.extra_names, extra, strict=True)},
        )
