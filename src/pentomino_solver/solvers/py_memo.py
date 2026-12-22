"""Memoized counting (dynamic programming): count the tilings without enumerating them.

Same search as ``bitmask`` (first empty cell, no region pruning), but the number of ways to
complete each state ``(occ, used)`` is cached: two partial tilings covering the same cells with the
same pieces lead to the same sub-problem, which is solved only once.

Contract of ``solve``:

- ``nodes`` counts the placements put on the board while really exploring; a placement leading to a
  cached state counts, the cached subtree below it does not;
- solutions found through the cache are rebuilt by descending only into states of non-zero count,
  so the kept solutions are the first ones of the plain enumeration, in the same order;
- ``limit`` and ``max_nodes`` stop the search; a state whose exploration was interrupted is never
  cached, since its count is only a lower bound.

No trace: a cache hit adds many solutions at once without replaying them.
"""

from __future__ import annotations

from time import perf_counter

from ..compiled import Compiled, compile_problem
from ..problem import Problem
from .base import SolveResult, Solver, register


def _search(cp: Compiled, limit, keep, max_nodes):
    masks = [int(m) for m in cp.masks]
    pbits = [1 << int(p) for p in cp.pids]
    offsets = [int(o) for o in cp.offsets]
    full = cp.full
    memo: dict[tuple[int, int], int] = {}  # (occ, used) -> number of completions
    chosen: list[int] = []
    saved: list[tuple[int, ...]] = []
    to_keep = keep if limit is None else min(keep, limit)
    state = {"found": 0, "nodes": 0, "hits": 0, "stop": False}

    def rebuild(occ: int, used: int, cell: int) -> None:
        """Append to ``saved`` the completions of a cached state, in enumeration order."""
        while occ >> cell & 1:
            cell += 1
        for i in range(offsets[cell], offsets[cell + 1]):
            m, pb = masks[i], pbits[i]
            if m & occ or used & pb:
                continue
            nocc = occ | m
            chosen.append(i)
            if nocc == full:
                saved.append(tuple(chosen))
            elif memo[nocc, used | pb]:
                rebuild(nocc, used | pb, cell + 1)
            chosen.pop()
            if len(saved) >= to_keep:
                return

    def completions(occ: int, used: int, cell: int) -> int:
        """Completions of the state; cached only if its exploration was not interrupted."""
        while occ >> cell & 1:
            cell += 1
        total = 0
        for i in range(offsets[cell], offsets[cell + 1]):
            m = masks[i]
            if m & occ:
                continue
            pb = pbits[i]
            if used & pb:
                continue
            if max_nodes is not None and state["nodes"] >= max_nodes:
                state["stop"] = "cap"
                return total
            state["nodes"] += 1
            chosen.append(i)
            nocc, nused = occ | m, used | pb
            if nocc == full:
                c = 1
                state["found"] += 1
                if len(saved) < to_keep:
                    saved.append(tuple(chosen))
            else:
                c = memo.get((nocc, nused))
                if c is None:
                    c = completions(nocc, nused, cell + 1)
                else:
                    state["hits"] += 1
                    state["found"] += c
                    if c and len(saved) < to_keep:
                        rebuild(nocc, nused, cell + 1)
            chosen.pop()
            total += c
            if limit is not None and state["found"] >= limit:
                state["stop"] = "limit"
            if state["stop"]:
                return total
        memo[occ, used] = total
        return total

    if cp.init_occ == full:
        state["found"] = 1
        if to_keep:
            saved.append(())
    else:
        completions(cp.init_occ, cp.init_used, 0)
    found = state["found"] if limit is None else min(state["found"], limit)
    return found, saved, state, len(memo)


@register
class MemoSolver(Solver):
    name = "memo"
    description = "Comme bitmask, en mémoïsant le nombre de complétions de chaque état (occ, used)"
    supports_trace = False

    def solve(self, problem: Problem, limit=1, keep=1, max_nodes=None, trace=None) -> SolveResult:
        self._check_trace(trace)
        cp = compile_problem(problem)
        t0 = perf_counter()
        found, saved, state, states = _search(cp, limit, keep, max_nodes)
        dt = perf_counter() - t0
        return SolveResult(
            self.name, found, [cp.to_solution(s) for s in saved], state["nodes"], dt,
            exhausted=not state["stop"], extra={"states": states, "hits": state["hits"]},
        )
