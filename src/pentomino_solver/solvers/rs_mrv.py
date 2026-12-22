"""``bitmask-mrv`` in Rust (see rust/src/mrv.rs): same tree as py_mrv."""

from __future__ import annotations

from .base import register
from .rs_base import RustSolver


@register
class RustMrvSolver(RustSolver):
    name = "rust-bitmask-mrv"
    description = "bitmask-mrv en Rust (PyO3), case la plus contrainte d'abord"
    function = "solve_mrv"

    def _args(self, cp):
        return cp.masks.tolist(), cp.pids.tolist(), cp.ncells, cp.full, cp.init_occ, cp.init_used
