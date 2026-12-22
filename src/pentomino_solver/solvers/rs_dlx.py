"""``dlx`` in Rust (see rust/src/dlx.rs): same tree as py_dlx."""

from __future__ import annotations

from .base import register
from .rs_base import RustSolver


@register
class RustDlxSolver(RustSolver):
    name = "rust-dlx"
    description = "dlx en Rust (PyO3), Algorithm X / Dancing Links"
    function = "solve_dlx"

    def _args(self, cp):
        return cp.masks.tolist(), cp.pids.tolist(), cp.ncells, cp.init_occ, cp.init_used
