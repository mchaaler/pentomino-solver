"""Search trace: the sequence of moves a solver makes, for replay and visualisation.

A trace is a flat list of events ``(kind, value)``:

- ``PLACE``    value = index of the placement in ``compile_problem(problem).placements``;
- ``REMOVE``   value = index of the placement taken back (always the last one placed);
- ``PRUNE``    value = an empty cell (bit index) proving the current branch is a dead end
  (bitmask-prune: lowest cell of a region whose size is not a multiple of 5;
  dlx: a cell that no remaining placement can cover);
- ``SOLUTION``  value = -1; the placements currently on the board form a solution.

Placements are referenced by index so that a trace stays compact; the table is
deterministic for a given problem, and ``to_dict`` embeds it for consumers
that do not have the Python code (the web UI).
"""

from __future__ import annotations

from array import array
from collections.abc import Iterator

from .compiled import Compiled, compile_problem
from .problem import Problem

PLACE, REMOVE, PRUNE, SOLUTION = 0, 1, 2, 3
KIND_NAMES = ("place", "remove", "prune", "solution")

DEFAULT_MAX_EVENTS = 1_000_000


class Trace:
    """Event recorder handed to ``Solver.solve(..., trace=...)``.

    Recording stops silently after ``max_events`` events (``truncated`` is then
    True); the solver itself keeps running, so its result is unaffected.
    """

    def __init__(self, max_events: int | None = DEFAULT_MAX_EVENTS) -> None:
        self.max_events = max_events
        self.kinds = array("b")
        self.values = array("q")
        self.truncated = False

    def __len__(self) -> int:
        return len(self.kinds)

    def _add(self, kind: int, value: int) -> None:
        if self.max_events is not None and len(self.kinds) >= self.max_events:
            self.truncated = True
            return
        self.kinds.append(kind)
        self.values.append(value)

    def place(self, index: int) -> None:
        self._add(PLACE, index)

    def remove(self, index: int) -> None:
        self._add(REMOVE, index)

    def prune(self, cell: int) -> None:
        self._add(PRUNE, cell)

    def solution(self) -> None:
        self._add(SOLUTION, -1)

    def events(self) -> Iterator[tuple[int, int]]:
        return zip(self.kinds, self.values)

    def count(self, kind: int) -> int:
        return self.kinds.count(kind)

    def solutions(self) -> list[tuple[int, ...]]:
        """Placement indices on the board at each SOLUTION event (replays the stack)."""
        stack: list[int] = []
        found: list[tuple[int, ...]] = []
        for kind, value in self.events():
            if kind == PLACE:
                stack.append(value)
            elif kind == REMOVE:
                if not stack or stack[-1] != value:
                    raise ValueError(f"remove of placement {value} does not match the stack top")
                stack.pop()
            elif kind == SOLUTION:
                found.append(tuple(stack))
        return found

    def to_dict(self, problem: Problem, solver: str = "", result=None) -> dict:
        """JSON-ready form, self-contained (problem and placement table included)."""
        cp: Compiled = compile_problem(problem)
        data = {
            "version": 1,
            "solver": solver,
            "problem": {
                "width": problem.width,
                "fixed": [{"piece": p.piece, "cells": list(p.cells)} for p in problem.fixed],
                "allowed": None if problem.allowed is None else sorted(problem.allowed),
            },
            "placements": [{"piece": p.piece, "cells": list(p.cells)} for p in cp.placements],
            "kinds": list(KIND_NAMES),
            "events": [[k, v] for k, v in self.events()],
            "truncated": self.truncated,
        }
        if result is not None:
            data["result"] = {
                "count": result.count,
                "nodes": result.nodes,
                "exhausted": result.exhausted,
                "seconds": result.seconds,
            }
        return data
