"""Naive backtracking on a grid of lists (no precomputation, no pruning)."""

from __future__ import annotations

from time import perf_counter

from ..compiled import compile_problem
from ..pieces import HEIGHT, ORIENTATIONS, bit
from ..problem import Placement, Problem
from .base import SolveResult, Solver, register


@register
class NaiveSolver(Solver):
    name = "naive"
    description = "Backtracking sur grille, première case vide, toutes pièces/orientations"
    supports_trace = True

    def solve(self, problem: Problem, limit=1, keep=1, max_nodes=None, trace=None) -> SolveResult:
        self._check_trace(trace)
        # The naive solver builds its own placements; the trace refers to the shared table.
        index_of = (
            {p: i for i, p in enumerate(compile_problem(problem).placements)}
            if trace is not None else None
        )
        t0 = perf_counter()
        w = problem.width
        grid = [[False] * w for _ in range(HEIGHT)]
        for p in problem.fixed:
            for b in p.cells:
                grid[b % HEIGHT][b // HEIGHT] = True
        pool = list(problem.pool)

        # Each orientation is anchored on its first cell (column-first order).
        anchored: dict[str, list[list[tuple[int, int]]]] = {}
        for name in pool:
            lst = []
            for orient in ORIENTATIONS[name]:
                cells = sorted(orient, key=lambda rc: (rc[1], rc[0]))
                ar, ac = cells[0]
                lst.append([(r - ar, c - ac) for r, c in cells])
            anchored[name] = lst

        used: set[str] = set()
        chosen: list[Placement] = []
        saved: list = []
        count = nodes = 0
        stop = False

        def first_empty():
            for c in range(w):
                for r in range(HEIGHT):
                    if not grid[r][c]:
                        return r, c
            return None

        def dfs(remaining: int) -> None:
            nonlocal count, nodes, stop
            if remaining == 0:
                if trace is not None:
                    trace.solution()
                count += 1
                if len(saved) < keep:
                    saved.append(tuple(sorted(problem.fixed + tuple(chosen), key=lambda p: p.piece)))
                if limit is not None and count >= limit:
                    stop = True
                return
            r0, c0 = first_empty()
            for name in pool:
                if name in used:
                    continue
                for rel in anchored[name]:
                    cells = [(r0 + dr, c0 + dc) for dr, dc in rel]
                    if any(not (0 <= r < HEIGHT and 0 <= c < w) or grid[r][c] for r, c in cells):
                        continue
                    if max_nodes is not None and nodes >= max_nodes:
                        stop = True
                        return
                    nodes += 1
                    for r, c in cells:
                        grid[r][c] = True
                    used.add(name)
                    pl = Placement(name, tuple(sorted(bit(r, c) for r, c in cells)))
                    chosen.append(pl)
                    if trace is not None:
                        trace.place(index_of[pl])
                    dfs(remaining - 1)
                    chosen.pop()
                    if trace is not None:
                        trace.remove(index_of[pl])
                    used.discard(name)
                    for r, c in cells:
                        grid[r][c] = False
                    if stop:
                        return

        dfs(problem.to_place)
        return SolveResult(
            self.name, count, saved, nodes, perf_counter() - t0,
            exhausted=not stop,
        )
