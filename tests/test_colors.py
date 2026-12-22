"""Piece colours: one palette everywhere, every pair clearly distinct."""

import itertools
import re
from pathlib import Path

from pentomino_solver.pieces import PIECE_COLORS, PIECE_NAMES
from pentomino_solver.problem import Problem, render
from pentomino_solver.solvers import get_solver

APP_JS = Path(__file__).resolve().parents[1] / "src" / "pentomino_solver" / "web" / "static" / "app.js"


def _lab(hex_color: str) -> tuple[float, float, float]:
    """sRGB hex colour to CIELAB (D65)."""
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    fx, fy, fz = (t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116 for t in (x, y, z))
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def test_every_piece_has_a_colour():
    assert sorted(PIECE_COLORS) == list(PIECE_NAMES)
    assert all(re.fullmatch(r"#[0-9a-f]{6}", c) for c in PIECE_COLORS.values())


def test_web_interface_uses_the_same_palette():
    block = re.search(r"const COLORS = \{(.*?)\};", APP_JS.read_text(encoding="utf-8"), re.S).group(1)
    assert dict(re.findall(r'([A-Z]): "(#[0-9a-f]{6})"', block)) == PIECE_COLORS


def test_colours_are_pairwise_distinct():
    # CIE76 distance; about 2.3 is a just noticeable difference. The former palette had N and X at 4.
    labs = {p: _lab(c) for p, c in PIECE_COLORS.items()}
    closest = min(itertools.combinations(PIECE_NAMES, 2), key=lambda pq: _dist(labs[pq[0]], labs[pq[1]]))
    assert _dist(labs[closest[0]], labs[closest[1]]) >= 25, closest


def _dist(a, b) -> float:
    return sum((u - v) ** 2 for u, v in zip(a, b)) ** 0.5


def test_terminal_render_uses_the_palette():
    problem = Problem(5)
    solution = get_solver("bitmask-prune").solve(problem, limit=1, keep=1).solutions[0]
    out = render(problem, solution, color=True)
    for p in solution:
        r, g, b = (int(PIECE_COLORS[p.piece][i:i + 2], 16) for i in (1, 3, 5))
        assert f"\x1b[48;2;{r};{g};{b}m" in out
