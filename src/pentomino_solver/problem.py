"""Model of a Katamino problem: 5 x width board, pre-placed pieces, pool."""

from __future__ import annotations

from dataclasses import dataclass

from .pieces import HEIGHT, MAX_WIDTH, PIECE_COLORS, PIECE_NAMES, bit, identify, unbit


@dataclass(frozen=True)
class Placement:
    """A placed piece: its name and the bit indices of its 5 cells."""

    piece: str
    cells: tuple[int, ...]

    @property
    def mask(self) -> int:
        m = 0
        for b in self.cells:
            m |= 1 << b
        return m


@dataclass(frozen=True)
class Problem:
    """Exactly fill a 5 x ``width`` board.

    - ``fixed``: pieces already placed (challenge card), immovable.
    - ``allowed``: pool of pieces usable to complete the board. ``None`` =
      all pieces not placed; they are chosen freely
      (this is the "free" board case).
    """

    width: int
    fixed: tuple[Placement, ...] = ()
    allowed: frozenset[str] | None = None

    def __post_init__(self) -> None:
        if not 1 <= self.width <= MAX_WIDTH:
            raise ValueError(f"width {self.width} out of 1..{MAX_WIDTH}")
        occ = 0
        names = set()
        for p in self.fixed:
            if p.piece not in PIECE_NAMES:
                raise ValueError(f"unknown piece: {p.piece!r}")
            if p.piece in names:
                raise ValueError(f"piece {p.piece} placed twice")
            names.add(p.piece)
            if len(set(p.cells)) != 5 or min(p.cells) < 0 or identify([unbit(b) for b in p.cells]) != p.piece:
                raise ValueError(f"the cells of piece {p.piece} do not form the pentomino {p.piece}")
            if max(p.cells) >= self.width * HEIGHT:
                raise ValueError(f"piece {p.piece} outside the board")
            if occ & p.mask:
                raise ValueError(f"piece {p.piece} overlaps another one")
            occ |= p.mask
        if self.allowed is not None:
            bad = set(self.allowed) - set(PIECE_NAMES)
            if bad:
                raise ValueError(f"unknown pieces in the pool: {sorted(bad)}")
            if set(self.allowed) & names:
                raise ValueError("a piece is both placed and in the pool")
        if len(self.pool) < self.to_place:
            raise ValueError(
                f"{self.to_place} pieces must be placed but the pool only has {len(self.pool)}"
            )

    @property
    def cells(self) -> int:
        return self.width * HEIGHT

    @property
    def to_place(self) -> int:
        """Number of pieces to add to fill the board."""
        return self.width - len(self.fixed)

    @property
    def pool(self) -> tuple[str, ...]:
        placed = {p.piece for p in self.fixed}
        base = PIECE_NAMES if self.allowed is None else sorted(self.allowed)
        return tuple(n for n in base if n not in placed)

    @property
    def fixed_mask(self) -> int:
        m = 0
        for p in self.fixed:
            m |= p.mask
        return m

    # ------------------------------------------------------------------ text
    @staticmethod
    def from_rows(rows: list[str], use: str | None = None) -> "Problem":
        """Build a problem from 5 lines of text.

        ``.`` = empty cell, a pentomino letter = cell occupied by that piece
        (all cells with the same letter must form the piece).
        ``use`` = letters of the pool pieces (otherwise: free).
        """
        if len(rows) != HEIGHT:
            raise ValueError(f"expected {HEIGHT} rows, got {len(rows)}")
        width = len(rows[0])
        if any(len(r) != width for r in rows):
            raise ValueError("rows have different lengths")
        groups: dict[str, list[tuple[int, int]]] = {}
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                if ch != ".":
                    groups.setdefault(ch, []).append((r, c))
        fixed = []
        for letter, cells in sorted(groups.items()):
            if len(cells) != 5 or identify(cells) != letter:
                raise ValueError(f"the {letter!r} cells do not form the {letter} pentomino")
            fixed.append(Placement(letter, tuple(sorted(bit(r, c) for r, c in cells))))
        allowed = frozenset(use) if use else None
        return Problem(width, tuple(fixed), allowed)


def render(problem: Problem, solution: tuple[Placement, ...], color: bool = False) -> str:
    """Draw a solution (5 lines). The challenge pieces are in lowercase."""
    grid = [["." for _ in range(problem.width)] for _ in range(HEIGHT)]
    fixed_names = {p.piece for p in problem.fixed}
    for p in solution:
        for b in p.cells:
            r, c = unbit(b)
            grid[r][c] = p.piece
    out = []
    for row in grid:
        cells = []
        for ch in row:
            txt = ch.lower() if ch in fixed_names else ch
            if color and ch != ".":
                r, g, b = (int(PIECE_COLORS[ch][i:i + 2], 16) for i in (1, 3, 5))
                txt = f"\x1b[48;2;{r};{g};{b}m\x1b[38;2;29;29;29m {txt} \x1b[0m"
            else:
                txt = f" {txt} "
            cells.append(txt)
        out.append("".join(cells))
    return "\n".join(out)
