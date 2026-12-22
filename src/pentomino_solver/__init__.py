"""Pentomino Solver: game model and interchangeable solvers."""

from .cards import Card, load_cards, parse_card, parse_cards
from .problem import Placement, Problem, render
from .solvers import REGISTRY, SolveResult, get_solver
from .trace import Trace

__all__ = [
    "Card", "Placement", "Problem", "REGISTRY", "SolveResult", "Trace",
    "get_solver", "load_cards", "parse_card", "parse_cards", "render",
]
