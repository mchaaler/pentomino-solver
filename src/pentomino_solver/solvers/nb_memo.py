"""``memo`` compiled with Numba: same nodes, cached states, hits and kept solutions as py_memo.

Two differences with the Python version, for the compiler: the recursion becomes an explicit stack,
and the cache is a hash table written by hand (open addressing, linear probing). It is a single
array where slot ``k`` takes two integers side by side, so that a lookup reads one place in memory:
``table[2k]`` is ``occ``, ``table[2k + 1]`` holds ``used`` (high 32 bits) and the count (low 32 bits).
"""

from __future__ import annotations

import numpy as np

from .base import register
from .nb_base import HAVE_NUMBA, NumbaSolver

if HAVE_NUMBA:
    from numba import njit

    U1 = np.uint64(1)
    U2 = np.uint64(2)
    EMPTY = np.uint64(2**64 - 1)  # free slot of the table: a board has at most 60 cells
    MIX1 = np.uint64(0x9E3779B97F4A7C15)
    MIX2 = np.uint64(0xD6E8FEB86659FD93)
    U32 = np.uint64(32)
    LOW32 = np.uint64(2**32 - 1)

    @njit(cache=True)
    def _slot(table, occ, used):
        """Index in ``table`` of the state, or of the free slot where to insert it."""
        last = np.uint64(len(table) - 2)  # the number of slots is a power of 2
        h = (occ ^ (np.uint64(used) * MIX1)) * MIX2
        h = (h ^ (h >> U32)) * MIX1
        k = (h ^ (h >> U32)) & last  # even: slots are pairs
        while table[k] != EMPTY and (table[k] != occ or table[k + U1] >> U32 != np.uint64(used)):
            k = (k + U2) & last
        return k

    @njit(cache=True)
    def _grown(table):
        """The same table, twice as large."""
        new = np.full(2 * len(table), EMPTY, dtype=np.uint64)
        for i in range(0, len(table), 2):
            if table[i] != EMPTY:
                k = _slot(new, table[i], table[i + 1] >> U32)
                new[k] = table[i]
                new[k + U1] = table[i + 1]
        return new

    @njit(cache=True)
    def _rebuild(masks, pids, offsets, full, table, occ, used, cell, chosen, base, saved, keep, out):
        """Write to ``out`` the completions of a cached state, in enumeration order.

        ``chosen[:base]`` leads to the state; return the new number of saved solutions.
        """
        occs = np.zeros(len(chosen), dtype=np.uint64)
        useds = np.zeros(len(chosen), dtype=np.int64)
        cells = np.zeros(len(chosen), dtype=np.int64)
        cur = np.zeros(len(chosen), dtype=np.int64)
        while (occ >> np.uint64(cell)) & U1:
            cell += 1
        occs[base] = occ
        useds[base] = used
        cells[base] = cell
        cur[base] = offsets[cell]
        depth = base
        while depth >= base:
            if cur[depth] >= offsets[cells[depth] + 1]:
                depth -= 1
                continue
            i = cur[depth]
            cur[depth] += 1
            m = masks[i]
            pbit = np.int64(1) << pids[i]
            if m & occs[depth] or useds[depth] & pbit:
                continue
            chosen[depth] = i
            nocc = occs[depth] | m
            nused = useds[depth] | pbit
            if nocc == full:
                for j in range(depth + 1):
                    out[saved, j] = chosen[j]
                out[saved, depth + 1] = -1
                saved += 1
                if saved >= keep:
                    break
                continue
            if table[_slot(table, nocc, nused) + U1] & LOW32 == 0:
                continue
            c = cells[depth] + 1
            while (nocc >> np.uint64(c)) & U1:
                c += 1
            depth += 1
            occs[depth] = nocc
            useds[depth] = nused
            cells[depth] = c
            cur[depth] = offsets[c]
        return saved

    @njit(cache=True)
    def _search(masks, pids, offsets, full, init_occ, init_used, limit, keep, max_nodes, out):
        """Return (count, nodes, stop, states, hits); stop: 0 exhaustive, 1 limit, 2 cap."""
        depth_max = 14
        occs = np.zeros(depth_max, dtype=np.uint64)
        useds = np.zeros(depth_max, dtype=np.int64)
        cells = np.zeros(depth_max, dtype=np.int64)
        cur = np.zeros(depth_max, dtype=np.int64)
        totals = np.zeros(depth_max, dtype=np.int64)  # completions found so far for each open state
        chosen = np.zeros(depth_max, dtype=np.int64)

        found = 0
        nodes = 0
        stop = 0
        states = 0
        hits = 0
        saved = 0
        if limit > 0:
            keep = min(keep, limit)
        if init_occ == full:
            if keep > 0:
                out[0, 0] = -1
            return 1, nodes, stop, states, hits

        table = np.full(1 << 13, EMPTY, dtype=np.uint64)
        cell = 0
        while (init_occ >> np.uint64(cell)) & U1:
            cell += 1
        occs[0] = init_occ
        useds[0] = init_used
        cells[0] = cell
        cur[0] = offsets[cell]
        depth = 0
        while depth >= 0:
            if cur[depth] >= offsets[cells[depth] + 1]:
                # state fully explored: cache it, then add it to the state above
                k = _slot(table, occs[depth], useds[depth])
                table[k] = occs[depth]
                table[k + U1] = np.uint64(useds[depth]) << U32 | np.uint64(totals[depth])
                states += 1
                if 4 * states > len(table):  # more than half full
                    table = _grown(table)
                depth -= 1
                if depth >= 0:
                    totals[depth] += totals[depth + 1]
                continue
            i = cur[depth]
            cur[depth] += 1
            m = masks[i]
            if m & occs[depth]:
                continue
            pbit = np.int64(1) << pids[i]
            if useds[depth] & pbit:
                continue
            if max_nodes > 0 and nodes >= max_nodes:
                stop = 2
                break
            nodes += 1
            chosen[depth] = i
            nocc = occs[depth] | m
            nused = useds[depth] | pbit
            if nocc == full:
                count = 1
                if saved < keep:
                    for j in range(depth + 1):
                        out[saved, j] = chosen[j]
                    out[saved, depth + 1] = -1
                    saved += 1
            else:
                k = _slot(table, nocc, nused)
                if table[k] == EMPTY:  # unknown state: explore it
                    c = cells[depth] + 1
                    while (nocc >> np.uint64(c)) & U1:
                        c += 1
                    depth += 1
                    occs[depth] = nocc
                    useds[depth] = nused
                    cells[depth] = c
                    cur[depth] = offsets[c]
                    totals[depth] = 0
                    continue
                count = np.int64(table[k + U1] & LOW32)
                hits += 1
                if count > 0 and saved < keep:
                    saved = _rebuild(masks, pids, offsets, full, table, nocc, nused, cells[depth] + 1,
                                     chosen, depth + 1, saved, keep, out)
            totals[depth] += count
            found += count
            if limit > 0 and found >= limit:
                found = limit  # a cache hit can jump over the limit
                stop = 1
                break
        return found, nodes, stop, states, hits


@register
class NumbaMemoSolver(NumbaSolver):
    name = "numba-memo"
    description = "Memo compilé Numba : mémoïsation des états (occ, used)"
    extra_names = ("states", "hits")

    def _kernel(self, cp, limit, keep, max_nodes, out):
        return _search(
            cp.masks, cp.pids, cp.offsets,
            np.uint64(cp.full), np.uint64(cp.init_occ), np.int64(cp.init_used),
            limit, keep, max_nodes, out,
        )
