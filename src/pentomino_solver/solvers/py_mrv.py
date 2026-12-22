"""Bitmask backtracking that fills the most constrained cell first (MRV heuristic).

Same representation as ``bitmask`` (masks ``occ`` / ``used``, compiled placements), but at each
step the solver picks the empty cell with the fewest compatible placements (Minimum Remaining
Values) instead of the first empty cell.

The rules below make it walk exactly the same tree as ``dlx`` (same moves, same trace):

- a candidate of a cell is a placement covering it, disjoint from ``occ``, whose piece is not in ``used``;
- ties between cells go to the smallest cell;
- candidates are tried in increasing order of their index in the compiled table;
- a cell without candidate ends the branch, with a ``prune`` event on that cell.

No region pruning here, to isolate the effect of the heuristic.
"""

from __future__ import annotations

from time import perf_counter

from ..compiled import Compiled, compile_problem
from ..problem import Problem
from .base import SolveResult, Solver, register


def _placements_by_cell(cp: Compiled, masks: list[int]) -> list[list[int]]:
    """For each cell, the indices (increasing) of the placements that cover it."""
    covers: list[list[int]] = [[] for _ in range(cp.ncells)]
    for i, m in enumerate(masks):
        while m:
            low = m & -m
            covers[low.bit_length() - 1].append(i)
            m ^= low
    return covers


def _search(cp: Compiled, limit, keep, max_nodes, trace=None):
    masks = [int(m) for m in cp.masks]
    pbits = [1 << int(p) for p in cp.pids]
    covers = _placements_by_cell(cp, masks)
    full = cp.full
    chosen: list[int] = []
    saved: list[tuple[int, ...]] = []
    state = {"count": 0, "nodes": 0, "stop": False}

    def most_constrained(occ: int, used: int) -> tuple[int, int]:
        """(cell, number of candidates): fewest candidates, smallest cell on ties."""
        best, best_n = -1, len(masks) + 1
        free = full & ~occ
        while free:
            low = free & -free
            free ^= low
            cell = low.bit_length() - 1
            n = 0
            for i in covers[cell]:
                if not masks[i] & occ and not used & pbits[i]:
                    n += 1
                    if n >= best_n:  # cannot beat the current best: stop counting
                        break
            if n < best_n:
                best, best_n = cell, n
                if n == 0:
                    break
        return best, best_n

    def dfs(occ: int, used: int) -> None:
        if occ == full:
            if trace is not None:
                trace.solution()
            state["count"] += 1
            if len(saved) < keep:
                saved.append(tuple(chosen))
            if limit is not None and state["count"] >= limit:
                state["stop"] = "limit"
            return
        cell, n = most_constrained(occ, used)
        if n == 0:
            if trace is not None:
                trace.prune(cell)
            return
        for i in covers[cell]:
            m = masks[i]
            pb = pbits[i]
            if m & occ or used & pb:
                continue
            if max_nodes is not None and state["nodes"] >= max_nodes:
                state["stop"] = "cap"
                return
            state["nodes"] += 1
            chosen.append(i)
            if trace is not None:
                trace.place(i)
            dfs(occ | m, used | pb)
            chosen.pop()
            if trace is not None:
                trace.remove(i)
            if state["stop"]:
                return

    dfs(cp.init_occ, cp.init_used)
    return state, saved


@register
class BitmaskMrvSolver(Solver):
    name = "bitmask-mrv"
    description = "Masques de bits, case la plus contrainte d'abord (MRV, même arbre que dlx)"
    supports_trace = True

    def solve(self, problem: Problem, limit=1, keep=1, max_nodes=None, trace=None) -> SolveResult:
        self._check_trace(trace)
        cp = compile_problem(problem)
        t0 = perf_counter()
        state, saved = _search(cp, limit, keep, max_nodes, trace)
        dt = perf_counter() - t0
        return SolveResult(
            self.name, state["count"], [cp.to_solution(s) for s in saved],
            state["nodes"], dt, exhausted=not state["stop"],
        )
