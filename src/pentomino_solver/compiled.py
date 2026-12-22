"""The "compiled" form of a problem, shared by all backends.

All possible placements (piece x orientation x position) are precomputed
as 64-bit masks, sorted by their lowest cell (CSR format): when filling
the first empty cell ``k``, only the placements in
``offsets[k]:offsets[k+1]`` can cover it.

This numpy array format is also what is passed to Numba and to the Rust extension,
so that all backends solve exactly the same problem.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from .pieces import HEIGHT, ORIENTATIONS, PIECE_NAMES
from .problem import Placement, Problem


@dataclass(frozen=True)
class Compiled:
    problem: Problem
    ncells: int
    full: int  # mask of all board cells
    init_occ: int  # cells occupied by the placed pieces
    init_used: int  # bitmask of the placed pieces (bit = index in PIECE_NAMES)
    placements: tuple[Placement, ...]  # sorted by lowest cell
    masks: np.ndarray  # uint64, one mask per placement
    pids: np.ndarray  # int32, index of the piece in PIECE_NAMES
    offsets: np.ndarray  # int32, size ncells + 1
    not_row0: int  # mask of all cells except row 0 (for neighbours)
    not_row4: int

    def to_solution(self, indices) -> tuple[Placement, ...]:
        chosen = tuple(self.placements[i] for i in indices)
        return tuple(sorted(self.problem.fixed + chosen, key=lambda p: p.piece))


@lru_cache(maxsize=256)
def compile_problem(problem: Problem) -> Compiled:
    width = problem.width
    ncells = problem.cells
    full = (1 << ncells) - 1
    init_occ = problem.fixed_mask
    init_used = 0
    for p in problem.fixed:
        init_used |= 1 << PIECE_NAMES.index(p.piece)

    found: list[tuple[int, int, Placement]] = []
    for name in problem.pool:
        pid = PIECE_NAMES.index(name)
        for orient in ORIENTATIONS[name]:
            h = max(r for r, _ in orient) + 1
            w = max(c for _, c in orient) + 1
            for c0 in range(width - w + 1):
                for r0 in range(HEIGHT - h + 1):
                    cells = tuple(sorted((c0 + c) * HEIGHT + (r0 + r) for r, c in orient))
                    pl = Placement(name, cells)
                    m = pl.mask
                    if m & init_occ:
                        continue
                    found.append((cells[0], pid, pl))
    found.sort(key=lambda t: (t[0], t[1], t[2].cells))

    placements = tuple(t[2] for t in found)
    masks = np.array([p.mask for p in placements], dtype=np.uint64)
    pids = np.array([t[1] for t in found], dtype=np.int32)
    offsets = np.zeros(ncells + 1, dtype=np.int32)
    for low, _, _ in found:
        offsets[low + 1] += 1
    offsets = np.cumsum(offsets, dtype=np.int32)

    row0 = sum(1 << (c * HEIGHT) for c in range(width))
    row4 = sum(1 << (c * HEIGHT + 4) for c in range(width))
    return Compiled(
        problem, ncells, full, init_occ, init_used, placements, masks, pids, offsets,
        full & ~row0, full & ~row4,
    )
