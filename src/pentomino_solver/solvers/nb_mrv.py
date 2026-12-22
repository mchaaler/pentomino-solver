"""``bitmask-mrv`` compiled with Numba: same tree as py_mrv (and dlx), same code as rust/src/mrv.rs."""

from __future__ import annotations

import numpy as np

from .base import register
from .nb_base import HAVE_NUMBA, NumbaSolver

if HAVE_NUMBA:
    from numba import njit

    U1 = np.uint64(1)

    @njit(cache=True)
    def _placements_by_cell(masks, ncells):
        """CSR table: covers[starts[b]:starts[b + 1]] = placements covering cell b, increasing."""
        starts = np.zeros(ncells + 1, dtype=np.int64)
        for b in range(ncells):
            n = 0
            for i in range(len(masks)):
                if (masks[i] >> np.uint64(b)) & U1:
                    n += 1
            starts[b + 1] = starts[b] + n
        covers = np.zeros(starts[ncells], dtype=np.uint32)
        k = 0
        for b in range(ncells):
            for i in range(len(masks)):
                if (masks[i] >> np.uint64(b)) & U1:
                    covers[k] = i
                    k += 1
        return starts, covers

    @njit(cache=True)
    def _most_constrained(masks, pids, starts, covers, ncells, occ, used):
        """Empty cell with the fewest candidates (smallest on ties), -1 if a cell has none."""
        best = -1
        best_n = len(masks) + 1
        for cell in range(ncells):
            if (occ >> np.uint64(cell)) & U1:
                continue
            n = 0
            for k in range(starts[cell], starts[cell + 1]):
                i = covers[k]
                if masks[i] & occ or used & (np.int64(1) << pids[i]):
                    continue
                n += 1
                if n >= best_n:  # cannot beat the current best: stop counting
                    break
            if n == 0:
                return -1
            if n < best_n:
                best = cell
                best_n = n
        return best

    @njit(cache=True)
    def _search(masks, pids, ncells, full, init_occ, init_used, limit, keep, max_nodes, out):
        """Return (count, nodes, stop); stop: 0 exhaustive, 1 limit, 2 cap."""
        depth_max = 14
        occs = np.zeros(depth_max, dtype=np.uint64)
        useds = np.zeros(depth_max, dtype=np.int64)
        cur = np.zeros(depth_max, dtype=np.int64)
        end = np.zeros(depth_max, dtype=np.int64)
        chosen = np.zeros(depth_max, dtype=np.int64)

        count = 0
        nodes = 0
        saved = 0
        stop = 0
        if init_occ == full:
            count = 1
            if keep > 0:
                out[0, 0] = -1
            return count, nodes, stop

        starts, covers = _placements_by_cell(masks, ncells)
        cell = _most_constrained(masks, pids, starts, covers, ncells, init_occ, init_used)
        if cell < 0:
            return count, nodes, stop
        occs[0] = init_occ
        useds[0] = init_used
        cur[0] = starts[cell]
        end[0] = starts[cell + 1]
        depth = 0
        while depth >= 0:
            if cur[depth] >= end[depth]:
                depth -= 1
                continue
            i = covers[cur[depth]]
            cur[depth] += 1
            m = masks[i]
            occ = occs[depth]
            if m & occ:
                continue
            pbit = np.int64(1) << pids[i]
            if useds[depth] & pbit:
                continue
            if max_nodes > 0 and nodes >= max_nodes:
                stop = 2
                break
            nodes += 1
            chosen[depth] = i
            nocc = occ | m
            if nocc == full:
                if saved < keep:
                    for k in range(depth + 1):
                        out[saved, k] = chosen[k]
                    out[saved, depth + 1] = -1
                    saved += 1
                count += 1
                if limit > 0 and count >= limit:
                    stop = 1
                    break
                continue
            nused = useds[depth] | pbit
            cell = _most_constrained(masks, pids, starts, covers, ncells, nocc, nused)
            if cell < 0:
                continue
            depth += 1
            occs[depth] = nocc
            useds[depth] = nused
            cur[depth] = starts[cell]
            end[depth] = starts[cell + 1]
        return count, nodes, stop


@register
class NumbaMrvSolver(NumbaSolver):
    name = "numba-bitmask-mrv"
    description = "bitmask-mrv compilé Numba (case la plus contrainte d'abord)"

    def _kernel(self, cp, limit, keep, max_nodes, out):
        return _search(
            cp.masks, cp.pids, cp.ncells,
            np.uint64(cp.full), np.uint64(cp.init_occ), np.int64(cp.init_used),
            limit, keep, max_nodes, out,
        )
