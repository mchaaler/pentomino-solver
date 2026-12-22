"""The 12 pentominoes and their orientations.

Coordinate convention: (r, c) with r in 0..4 (row) and c = column.
Board cells are indexed "column first": bit = c * 5 + r.
So the "first empty cell" (the smallest) is at the top of the leftmost
unfilled column, which gives a good filling order.
"""

from __future__ import annotations

HEIGHT = 5
MAX_WIDTH = 12

_SHAPES: dict[str, list[str]] = {
    "F": [".##", "##.", ".#."],
    "I": ["#####"],
    "L": ["####", "#..."],
    "N": ["##..", ".###"],
    "P": ["##", "##", "#."],
    "T": ["###", ".#.", ".#."],
    "U": ["#.#", "###"],
    "V": ["#..", "#..", "###"],
    "W": ["#..", "##.", ".##"],
    "X": [".#.", "###", ".#."],
    "Y": [".#..", "####"],
    "Z": ["##.", ".#.", ".##"],
}

PIECE_NAMES: tuple[str, ...] = tuple(sorted(_SHAPES))

# Display colour of each piece, shared by the web interface (copied in web/static/app.js, checked by
# tests/test_colors.py), the documentation figures and the terminal. Chosen so that every pair is far
# apart (CIEDE2000 >= 22, also >= 7 under simulated deuteranopia and protanopia) and the dark letters
# drawn on them stay readable (contrast >= 4.5 with #1d1d1d).
PIECE_COLORS: dict[str, str] = {
    "F": "#fe4f75", "I": "#4b9bcf", "L": "#fb6c2b", "N": "#79d7d3", "P": "#58a936", "T": "#f2bb3b",
    "U": "#8a80a0", "V": "#fcc1b6", "W": "#928564", "X": "#dbf09b", "Y": "#f07bfb", "Z": "#c9ccff",
}

Cells = tuple[tuple[int, int], ...]


def _normalize(cells) -> Cells:
    r0 = min(r for r, _ in cells)
    c0 = min(c for _, c in cells)
    return tuple(sorted((r - r0, c - c0) for r, c in cells))


def _orientations(cells: Cells) -> list[Cells]:
    """The (at most) 8 distinct orientations: 4 rotations x mirror."""
    seen: dict[Cells, None] = {}
    cur = list(cells)
    for _ in range(4):
        cur = [(c, -r) for r, c in cur]  # 90° rotation
        seen[_normalize(cur)] = None
        seen[_normalize([(r, -c) for r, c in cur])] = None  # mirror
    return list(seen)


BASE_SHAPES: dict[str, Cells] = {
    name: _normalize(
        [(r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch == "#"]
    )
    for name, rows in _SHAPES.items()
}

ORIENTATIONS: dict[str, list[Cells]] = {
    name: _orientations(cells) for name, cells in BASE_SHAPES.items()
}


def identify(cells) -> str | None:
    """Name of the pentomino matching a set of 5 cells (or None)."""
    norm = _normalize(cells)
    for name, orients in ORIENTATIONS.items():
        if norm in orients:
            return name
    return None


def bit(r: int, c: int) -> int:
    return c * HEIGHT + r


def unbit(b: int) -> tuple[int, int]:
    return b % HEIGHT, b // HEIGHT
