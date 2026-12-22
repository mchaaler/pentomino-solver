"""``dlx`` compiled with Numba: same tree as py_dlx, same code as rust/src/dlx.rs.

Same arrays as py_dlx (L, R, U, D, C, S, ROW), but the recursion becomes an explicit stack: ``cols``
is the column covered at each level, ``rows`` the node of the row being tried (the header before
the first one).
"""

from __future__ import annotations

import numpy as np

from .base import register
from .nb_base import HAVE_NUMBA, NumbaSolver

if HAVE_NUMBA:
    from numba import njit

    U1 = np.uint64(1)

    @njit(cache=True)
    def _build(masks, pids, ncells, init_occ, init_used):
        """Links of the exact cover matrix: a primary column per empty cell, a secondary one per piece."""
        n_pieces = 12
        col_of_cell = np.zeros(ncells, dtype=np.int64)
        n_prim = 0
        for b in range(ncells):
            if not (init_occ >> np.uint64(b)) & U1:
                n_prim += 1
                col_of_cell[b] = n_prim  # 0 = root header
        col_of_piece = np.zeros(n_pieces, dtype=np.int64)
        n_cols = n_prim + 1
        for p in range(n_pieces):
            if not (init_used >> p) & 1:
                col_of_piece[p] = n_cols
                n_cols += 1

        # unsigned indices: Numba then skips the handling of negative ones (twice as fast)
        size = n_cols + 6 * len(masks)  # 5 cells and 1 piece per placement
        L = np.arange(size).astype(np.uint32)
        R = np.arange(size).astype(np.uint32)
        U = np.arange(size).astype(np.uint32)
        D = np.arange(size).astype(np.uint32)
        C = np.arange(size).astype(np.uint32)
        S = np.zeros(n_cols, dtype=np.uint32)
        ROW = np.full(size, -1, dtype=np.int32)
        # ring of the primary columns only
        for j in range(n_prim + 1):
            L[j] = j - 1 if j > 0 else n_prim
            R[j] = j + 1 if j < n_prim else 0

        x = n_cols
        for i in range(len(masks)):
            first = x
            for b in range(ncells + 1):  # the cells, then the piece
                if b < ncells:
                    if not (masks[i] >> np.uint64(b)) & U1:
                        continue
                    col = col_of_cell[b]
                else:
                    col = col_of_piece[pids[i]]
                C[x] = col
                ROW[x] = i
                U[x] = U[col]
                D[x] = col
                D[U[col]] = x
                U[col] = x
                S[col] += 1
                L[x] = L[first]
                R[x] = first
                R[L[first]] = x
                L[first] = x
                x += 1
        return L, R, U, D, C, S, ROW

    @njit(cache=True)
    def _cover(L, R, U, D, C, S, c):
        L[R[c]] = L[c]
        R[L[c]] = R[c]
        i = D[c]
        while i != c:
            j = R[i]
            while j != i:
                U[D[j]] = U[j]
                D[U[j]] = D[j]
                S[C[j]] -= 1
                j = R[j]
            i = D[i]

    @njit(cache=True)
    def _uncover(L, R, U, D, C, S, c):
        i = U[c]
        while i != c:
            j = L[i]
            while j != i:
                S[C[j]] += 1
                U[D[j]] = j
                D[U[j]] = j
                j = L[j]
            i = U[i]
        L[R[c]] = c
        R[L[c]] = c

    @njit(cache=True)
    def _smallest_column(R, S):
        """Primary column with the fewest rows (first one on ties)."""
        c = R[0]
        j = R[c]
        while j != 0:
            if S[j] < S[c]:
                c = j
            j = R[j]
        return c

    @njit(cache=True)
    def _search(masks, pids, ncells, init_occ, init_used, limit, keep, max_nodes, out):
        """Return (count, nodes, stop); stop: 0 exhaustive, 1 limit, 2 cap."""
        depth_max = 14
        cols = np.zeros(depth_max, dtype=np.uint32)
        rows = np.zeros(depth_max, dtype=np.uint32)

        count = 0
        nodes = 0
        saved = 0
        stop = 0
        L, R, U, D, C, S, ROW = _build(masks, pids, ncells, init_occ, init_used)
        if R[0] == 0:
            count = 1
            if keep > 0:
                out[0, 0] = -1
            return count, nodes, stop

        c = _smallest_column(R, S)
        if S[c] == 0:
            return count, nodes, stop
        _cover(L, R, U, D, C, S, c)
        cols[0] = c
        rows[0] = c
        depth = 0
        while depth >= 0:
            c = cols[depth]
            r = rows[depth]
            if r != c:  # take back the previous row
                j = L[r]
                while j != r:
                    _uncover(L, R, U, D, C, S, C[j])
                    j = L[j]
            r = D[r]
            if r == c:
                _uncover(L, R, U, D, C, S, c)
                depth -= 1
                continue
            if max_nodes > 0 and nodes >= max_nodes:
                stop = 2
                break
            nodes += 1
            rows[depth] = r
            j = R[r]
            while j != r:
                _cover(L, R, U, D, C, S, C[j])
                j = R[j]
            if R[0] == 0:
                if saved < keep:
                    for k in range(depth + 1):
                        out[saved, k] = ROW[rows[k]]
                    out[saved, depth + 1] = -1
                    saved += 1
                count += 1
                if limit > 0 and count >= limit:
                    stop = 1
                    break
                continue
            c = _smallest_column(R, S)
            if S[c] == 0:
                continue
            _cover(L, R, U, D, C, S, c)
            depth += 1
            cols[depth] = c
            rows[depth] = c
        return count, nodes, stop


@register
class NumbaDlxSolver(NumbaSolver):
    name = "numba-dlx"
    description = "dlx compilé Numba (Algorithm X / Dancing Links)"

    def _kernel(self, cp, limit, keep, max_nodes, out):
        return _search(
            cp.masks, cp.pids, cp.ncells, np.uint64(cp.init_occ), np.int64(cp.init_used),
            limit, keep, max_nodes, out,
        )
