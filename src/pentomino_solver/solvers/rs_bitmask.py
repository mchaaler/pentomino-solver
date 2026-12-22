"""``bitmask`` in Rust, with or without region pruning (see rust/src/lib.rs)."""

from __future__ import annotations

from .base import register
from .rs_base import RustSolver, pentomino_rs


class _RustBitmask(RustSolver):
    function = "solve"
    prune = False

    def _args(self, cp):
        return (cp.masks.tolist(), cp.pids.tolist(), cp.offsets.tolist(),
                cp.full, cp.init_occ, cp.init_used, cp.not_row0, cp.not_row4)

    def _call(self, cp, limit, keep, max_nodes):
        return *pentomino_rs.solve(*self._args(cp), limit, keep, max_nodes, self.prune), {}


@register
class RustBitmaskSolver(_RustBitmask):
    name = "rust-bitmask"
    description = "Bitmask en Rust (PyO3), sans élagage"
    prune = False


@register
class RustPruneSolver(_RustBitmask):
    name = "rust-bitmask-prune"
    description = "Bitmask en Rust (PyO3) + élagage des régions"
    prune = True
