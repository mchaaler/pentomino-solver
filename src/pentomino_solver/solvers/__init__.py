"""Importing this package registers all available solvers."""

from . import nb_bitmask, nb_dlx, nb_memo, nb_mrv  # noqa: F401
from . import py_bitmask, py_dlx, py_memo, py_mrv, py_naive  # noqa: F401
from .base import REGISTRY, SolveResult, Solver, get_solver, register  # noqa: F401

# Rust backend (optional PyO3 extension, see rust/): registered, unavailable until it is built
from . import rs_bitmask, rs_dlx, rs_memo, rs_mrv  # noqa: F401,E402

# Answer Set Programming (optional clingo dependency): registered, unavailable without clingo
from . import asp  # noqa: F401,E402

# Constraint programming (optional OR-Tools dependency): registered, unavailable without OR-Tools
from . import cpsat  # noqa: F401,E402
