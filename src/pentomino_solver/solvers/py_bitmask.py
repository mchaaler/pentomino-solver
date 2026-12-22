"""Bitmask backtracking (Python integers), with or without pruning.

Pruning: after each placement, the empty cells are split into connected regions;
if a region's size is not a multiple of 5, no solution is possible.
"""

from __future__ import annotations

from time import perf_counter

from ..compiled import Compiled, compile_problem
from ..problem import Problem
from .base import SolveResult, Solver, register


def regions_ok(free: int, not_row0: int, not_row4: int) -> bool:
    """Do all connected regions of free cells have a size that is a multiple of 5?"""
    while free:
        reg = free & -free
        while True:
            nb = (
                reg | (reg << 5) | (reg >> 5)
                | ((reg >> 1) & not_row4)  # cell above
                | ((reg << 1) & not_row0)  # cell below
            ) & free
            if nb == reg:
                break
            reg = nb
        if reg.bit_count() % 5:
            return False
        free &= ~reg
    return True


def _lowest_bad_region(free: int, not_row0: int, not_row4: int) -> int:
    """Lowest cell of the first region whose size is not a multiple of 5 (-1 if none)."""
    while free:
        reg = free & -free
        while True:
            nb = (
                reg | (reg << 5) | (reg >> 5)
                | ((reg >> 1) & not_row4)
                | ((reg << 1) & not_row0)
            ) & free
            if nb == reg:
                break
            reg = nb
        if reg.bit_count() % 5:
            return (reg & -reg).bit_length() - 1
        free &= ~reg
    return -1


def _search(cp: Compiled, prune: bool, limit, keep, max_nodes, trace=None):
    masks = [int(m) for m in cp.masks]
    pbits = [1 << int(p) for p in cp.pids]
    offsets = [int(o) for o in cp.offsets]
    full, nr0, nr4 = cp.full, cp.not_row0, cp.not_row4
    chosen: list[int] = []
    saved: list[tuple[int, ...]] = []
    state = {"count": 0, "nodes": 0, "stop": False}

    def dfs(occ: int, used: int, cell: int) -> None:
        while occ >> cell & 1:
            cell += 1
        for i in range(offsets[cell], offsets[cell + 1]):
            m = masks[i]
            if m & occ:
                continue
            pb = pbits[i]
            if used & pb:
                continue
            if max_nodes is not None and state["nodes"] >= max_nodes:
                state["stop"] = "cap"
                return
            state["nodes"] += 1
            chosen.append(i)
            if trace is not None:
                trace.place(i)
            nocc = occ | m
            if nocc == full:
                if trace is not None:
                    trace.solution()
                state["count"] += 1
                if len(saved) < keep:
                    saved.append(tuple(chosen))
                if limit is not None and state["count"] >= limit:
                    state["stop"] = "limit"
            elif not prune or regions_ok(full & ~nocc, nr0, nr4):
                dfs(nocc, used | pb, cell + 1)
            elif trace is not None:
                trace.prune(_lowest_bad_region(full & ~nocc, nr0, nr4))
            chosen.pop()
            if trace is not None:
                trace.remove(i)
            if state["stop"]:
                return

    if cp.init_occ == full:
        state["count"] = 1
        saved.append(())
    else:
        dfs(cp.init_occ, cp.init_used, 0)
    return state, saved


class _BitmaskBase(Solver):
    prune = False

    supports_trace = True

    def solve(self, problem: Problem, limit=1, keep=1, max_nodes=None, trace=None) -> SolveResult:
        self._check_trace(trace)
        cp = compile_problem(problem)
        t0 = perf_counter()
        state, saved = _search(cp, self.prune, limit, keep, max_nodes, trace)
        dt = perf_counter() - t0
        return SolveResult(
            self.name, state["count"], [cp.to_solution(s) for s in saved],
            state["nodes"], dt, exhausted=not state["stop"],
        )


@register
class BitmaskSolver(_BitmaskBase):
    name = "bitmask"
    description = "Backtracking sur masques de bits, placements précalculés (CSR)"
    prune = False


@register
class BitmaskPruneSolver(_BitmaskBase):
    name = "bitmask-prune"
    description = "Comme bitmask + élagage des régions de taille non multiple de 5"
    prune = True
