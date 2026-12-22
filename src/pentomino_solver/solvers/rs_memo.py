"""``memo`` in Rust (see rust/src/memo.rs).

Same search and same contract as py_memo.py: same nodes, cached states, hits and kept solutions.
"""

from __future__ import annotations

from .base import register
from .rs_base import RustSolver


@register
class RustMemoSolver(RustSolver):
    name = "rust-memo"
    description = "Memo en Rust (PyO3) : mémoïsation des états (occ, used)"
    function = "solve_memo"

    def _args(self, cp):
        return (cp.masks.tolist(), cp.pids.tolist(), cp.offsets.tolist(),
                cp.full, cp.init_occ, cp.init_used)

    def _call(self, cp, limit, keep, max_nodes):
        *result, extra = super()._call(cp, limit, keep, max_nodes)
        *result, states, hits = result
        return *result, {"states": states, "hits": hits}
