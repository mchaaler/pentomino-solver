"""Knuth's Algorithm X with Dancing Links (exact cover).

- primary columns: the empty board cells (to be covered exactly once);
- secondary columns: the pieces (at most once each).
"""

from __future__ import annotations

from time import perf_counter

from ..compiled import compile_problem
from ..pieces import PIECE_NAMES
from ..problem import Problem
from .base import SolveResult, Solver, register


@register
class DlxSolver(Solver):
    name = "dlx"
    description = "Algorithm X / Dancing Links, colonne la plus contrainte d'abord"
    supports_trace = True

    def solve(self, problem: Problem, limit=1, keep=1, max_nodes=None, trace=None) -> SolveResult:
        self._check_trace(trace)
        cp = compile_problem(problem)
        t0 = perf_counter()

        free_cells = [b for b in range(cp.ncells) if not cp.init_occ >> b & 1]
        col_of_cell = {b: i + 1 for i, b in enumerate(free_cells)}  # 0 = root header
        cell_of_col = {c: b for b, c in col_of_cell.items()}
        n_prim = len(free_cells)
        piece_cols = {
            pid: n_prim + 1 + k
            for k, pid in enumerate(i for i in range(len(PIECE_NAMES)) if not cp.init_used >> i & 1)
        }
        n_cols = n_prim + 1 + len(piece_cols)

        L = list(range(n_cols))
        R = list(range(n_cols))
        U = list(range(n_cols))
        D = list(range(n_cols))
        C = list(range(n_cols))
        S = [0] * n_cols
        ROW: list[int] = [-1] * n_cols
        # ring of the primary columns only
        for j in range(n_prim + 1):
            L[j] = j - 1 if j else n_prim
            R[j] = j + 1 if j < n_prim else 0

        for i, pl in enumerate(cp.placements):
            cols = [col_of_cell[b] for b in pl.cells] + [piece_cols[int(cp.pids[i])]]
            first = -1
            for col in cols:
                x = len(L)
                L.append(x); R.append(x); U.append(U[col]); D.append(col)
                C.append(col); ROW.append(i)
                D[U[col]] = x
                U[col] = x
                S[col] += 1
                if first < 0:
                    first = x
                else:
                    L[x] = L[first]; R[x] = first
                    R[L[first]] = x
                    L[first] = x

        def cover(c: int) -> None:
            L[R[c]] = L[c]; R[L[c]] = R[c]
            i = D[c]
            while i != c:
                j = R[i]
                while j != i:
                    U[D[j]] = U[j]; D[U[j]] = D[j]
                    S[C[j]] -= 1
                    j = R[j]
                i = D[i]

        def uncover(c: int) -> None:
            i = U[c]
            while i != c:
                j = L[i]
                while j != i:
                    S[C[j]] += 1
                    U[D[j]] = j; D[U[j]] = j
                    j = L[j]
                i = U[i]
            L[R[c]] = c; R[L[c]] = c

        chosen: list[int] = []
        saved: list[tuple[int, ...]] = []
        st = {"count": 0, "nodes": 0, "stop": False}

        def search() -> None:
            if R[0] == 0:
                if trace is not None:
                    trace.solution()
                st["count"] += 1
                if len(saved) < keep:
                    saved.append(tuple(ROW[x] for x in chosen))
                if limit is not None and st["count"] >= limit:
                    st["stop"] = True
                return
            # primary column of smallest size
            c = R[0]
            best = S[c]
            j = R[c]
            while j != 0:
                if S[j] < best:
                    best, c = S[j], j
                j = R[j]
            if best == 0:
                if trace is not None:
                    trace.prune(cell_of_col[c])
                return
            cover(c)
            r = D[c]
            while r != c:
                if max_nodes is not None and st["nodes"] >= max_nodes:
                    st["stop"] = "cap"
                    break
                st["nodes"] += 1
                chosen.append(r)
                if trace is not None:
                    trace.place(ROW[r])
                j = R[r]
                while j != r:
                    cover(C[j])
                    j = R[j]
                search()
                chosen.pop()
                if trace is not None:
                    trace.remove(ROW[r])
                j = L[r]
                while j != r:
                    uncover(C[j])
                    j = L[j]
                if st["stop"]:
                    break
                r = D[r]
            uncover(c)

        search()
        dt = perf_counter() - t0
        return SolveResult(
            self.name, st["count"], [cp.to_solution(s) for s in saved],
            st["nodes"], dt, exhausted=not st["stop"],
        )
