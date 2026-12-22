"""Common solver interface and registry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, ClassVar

from ..problem import Placement, Problem

if TYPE_CHECKING:
    from ..trace import Trace

Solution = tuple[Placement, ...]

# Units in which a solver counts its effort (``nodes``) and caps it (``max_nodes``), with the
# label shown to the user. Efforts are only comparable between solvers of the same unit.
EFFORT_UNITS: dict[str, str] = {
    "placements": "placements essayés",  # backtracking solvers: placements put on the board
    "branches": "branches",  # constraint solvers (e.g. CP-SAT): search decisions
    "choices": "choix",  # answer set solvers (e.g. clingo): choice points
}
DEFAULT_EFFORT_UNIT = "placements"


@dataclass
class SolveResult:
    solver: str
    count: int  # solutions found (exact if ``exhausted``)
    solutions: list[Solution]  # at most ``keep`` solutions
    nodes: int  # search effort, in the solver's ``effort_unit``
    seconds: float
    exhausted: bool  # the whole search space was explored
    extra: dict = field(default_factory=dict)


class Solver(ABC):
    name: str = ""
    description: str = ""
    kind: str = "python"  # python | numba | rust | ...
    supports_trace: ClassVar[bool] = False  # can record a search trace (see trace.py)
    effort_unit: ClassVar[str] = DEFAULT_EFFORT_UNIT  # unit of ``nodes`` and ``max_nodes`` (EFFORT_UNITS)

    @classmethod
    def available(cls) -> tuple[bool, str]:
        """(available?, reason if unavailable)"""
        return True, ""

    @abstractmethod
    def solve(
        self,
        problem: Problem,
        limit: int | None = 1,
        keep: int = 1,
        max_nodes: int | None = None,
        trace: Trace | None = None,
    ) -> SolveResult:
        """Search for solutions.

        limit     : stop after this many solutions (None = all).
        keep      : number of solutions to keep in the result.
        max_nodes : effort cap, in ``effort_unit``; beyond it, ``exhausted`` is False
                    (cpsat can only apply it approximately, see cpsat.py).
        trace     : records the search moves (only if ``supports_trace``).
        """

    def _check_trace(self, trace: Trace | None) -> None:
        if trace is not None and not self.supports_trace:
            raise ValueError(f"solver {self.name!r} cannot record a search trace")

    def warmup(self) -> None:
        """Warm up the solver (JIT compilation, loading) before a benchmark."""
        self.solve(Problem(3), limit=1)


REGISTRY: dict[str, type[Solver]] = {}


def register(cls: type[Solver]) -> type[Solver]:
    REGISTRY[cls.name] = cls
    return cls


def get_solver(name: str) -> Solver:
    if name not in REGISTRY:
        raise KeyError(f"unknown solver: {name!r} (available: {', '.join(REGISTRY)})")
    ok, why = REGISTRY[name].available()
    if not ok:
        raise RuntimeError(f"solver {name!r} unavailable: {why}")
    return REGISTRY[name]()
