"""Bitmask backtracking compiled with Numba (same algorithm as py_bitmask)."""

from __future__ import annotations

import numpy as np

from .base import register
from .nb_base import HAVE_NUMBA, NumbaSolver

if HAVE_NUMBA:
    from numba import njit

    U1 = np.uint64(1)
    U5 = np.uint64(5)
    U0 = np.uint64(0)

    @njit(cache=True)
    def _regions_ok(free, not_row0, not_row4):
        while free != U0:
            reg = free & (~free + U1)  # lowest bit
            while True:
                nb = (
                    reg | (reg << U5) | (reg >> U5)
                    | ((reg >> U1) & not_row4)
                    | ((reg << U1) & not_row0)
                ) & free
                if nb == reg:
                    break
                reg = nb
            # popcount (Kernighan)
            n = 0
            x = reg
            while x != U0:
                x &= x - U1
                n += 1
            if n % 5 != 0:
                return False
            free &= ~reg
        return True

    @njit(cache=True)
    def _search(masks, pids, offsets, full, init_occ, init_used, not_row0, not_row4,
                limit, keep, max_nodes, prune, out):
        """Return (count, nodes, stop); stop: 0 exhaustive, 1 limit, 2 cap."""
        depth_max = 14
        occs = np.zeros(depth_max, dtype=np.uint64)
        useds = np.zeros(depth_max, dtype=np.int64)
        cells = np.zeros(depth_max, dtype=np.int64)
        cur = np.zeros(depth_max, dtype=np.int64)
        end = np.zeros(depth_max, dtype=np.int64)
        chosen = np.zeros(depth_max, dtype=np.int64)

        count = 0
        nodes = 0
        saved = 0
        if init_occ == full:
            count = 1
            if keep > 0:
                out[0, 0] = -1
                saved = 1
            return count, nodes, 0

        occs[0] = init_occ
        useds[0] = init_used
        cell = 0
        while (init_occ >> np.uint64(cell)) & U1:
            cell += 1
        cells[0] = cell
        cur[0] = offsets[cell]
        end[0] = offsets[cell + 1]
        depth = 0
        stop = 0
        while depth >= 0:
            if cur[depth] >= end[depth]:
                depth -= 1
                continue
            i = cur[depth]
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
            if prune and not _regions_ok(full & ~nocc, not_row0, not_row4):
                continue
            c = cells[depth] + 1
            while (nocc >> np.uint64(c)) & U1:
                c += 1
            depth += 1
            occs[depth] = nocc
            useds[depth] = useds[depth - 1] | pbit
            cells[depth] = c
            cur[depth] = offsets[c]
            end[depth] = offsets[c + 1]
        return count, nodes, stop


class _NumbaBitmask(NumbaSolver):
    prune = False

    def _kernel(self, cp, limit, keep, max_nodes, out):
        return _search(
            cp.masks, cp.pids, cp.offsets,
            np.uint64(cp.full), np.uint64(cp.init_occ), np.int64(cp.init_used),
            np.uint64(cp.not_row0), np.uint64(cp.not_row4),
            limit, keep, max_nodes, self.prune, out,
        )


@register
class NumbaBitmaskSolver(_NumbaBitmask):
    name = "numba-bitmask"
    description = "Bitmask compilé Numba (sans élagage)"
    prune = False


@register
class NumbaPruneSolver(_NumbaBitmask):
    name = "numba-bitmask-prune"
    description = "Bitmask compilé Numba + élagage des régions"
    prune = True
