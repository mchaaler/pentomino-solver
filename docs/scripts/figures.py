"""Generate the SVG illustrations of the documentation (docs/assets/figures/).

Run from the project root, after docs/scripts/bench.py for the charts:
    uv run python docs/scripts/figures.py
Everything is computed from the project code, so the figures follow the code.
clingo-search.svg needs clingo and cpsat-branches.svg needs OR-Tools (uv sync --group asp --group cpsat);
without them, the existing files are kept.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from pentomino_solver import Problem, Trace, get_solver
from pentomino_solver.compiled import compile_problem
from pentomino_solver.generator import generate_cards
from pentomino_solver.pieces import BASE_SHAPES, HEIGHT, ORIENTATIONS, PIECE_COLORS, PIECE_NAMES, unbit
from pentomino_solver.problem import Placement
from pentomino_solver.trace import PLACE, PRUNE, REMOVE, SOLUTION

DOCS = Path(__file__).resolve().parents[1]
OUT = DOCS / "assets" / "figures"
DATA = DOCS / "data" / "bench.json"

COLORS = PIECE_COLORS  # same colours as the web interface
TEXT, TEXT2, GRID, LINE, RED, GREEN = "#191919", "#666666", "#e7e4de", "#2b2b2b", "#c0392b", "#2e8b57"
SERIES = {"python": "#257de0", "numba": "#f47230", "rust": "#00b894", "clingo": "#8e5bd6",
          "ortools": "#d63384"}  # categorical slots 1-5
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"


def svg(width: float, height: float, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
        f'viewBox="0 0 {width:.0f} {height:.0f}" font-family="{FONT}">\n'
        '<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" '
        'patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="rgba(0,0,0,.28)" '
        'stroke-width="1.6"/></pattern></defs>\n'
        f'<rect width="100%" height="100%" fill="#ffffff"/>\n{body}</svg>\n'
    )


def save(name: str, content: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(content, encoding="utf-8", newline="\n")
    print("written", OUT / name)


def text(x, y, s, size=12, color=TEXT, anchor="middle", weight="normal") -> str:
    s = str(s).replace("&", "&amp;").replace("<", "&lt;")
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{weight}" dominant-baseline="middle">{s}</text>\n')


def arrow(x1, y1, x2, y2, color=LINE, dashed=False) -> str:
    a = math.atan2(y2 - y1, x2 - x1)
    tip = " ".join(f"{x2 - 10 * math.cos(a + d):.1f},{y2 - 10 * math.sin(a + d):.1f}" for d in (-0.45, 0.45))
    dash = ' stroke-dasharray="4 3"' if dashed else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2 - 6 * math.cos(a):.1f}" y2="{y2 - 6 * math.sin(a):.1f}" '
            f'stroke="{color}" stroke-width="2"{dash}/><polygon points="{x2},{y2} {tip}" fill="{color}"/>\n')


def board(x0, y0, width, pieces=(), cell=28, highlight=(), letters=True, numbers=False,
          outline=LINE, dim=(), marks=()) -> str:
    """A 5 x width board. pieces: iterable of (piece, cells, fixed)."""
    out = [f'<rect x="{x0}" y="{y0}" width="{width * cell}" height="{HEIGHT * cell}" fill="#fff"/>']
    for c in range(width + 1):
        out.append(f'<line x1="{x0 + c * cell}" y1="{y0}" x2="{x0 + c * cell}" y2="{y0 + HEIGHT * cell}" stroke="{GRID}"/>')
    for r in range(HEIGHT + 1):
        out.append(f'<line x1="{x0}" y1="{y0 + r * cell}" x2="{x0 + width * cell}" y2="{y0 + r * cell}" stroke="{GRID}"/>')
    for b in highlight:
        r, c = unbit(b)
        out.append(f'<rect x="{x0 + c * cell}" y="{y0 + r * cell}" width="{cell}" height="{cell}" fill="{RED}" fill-opacity=".6"/>')
        m, x, y = cell * 0.3, x0 + c * cell, y0 + r * cell
        out.append(f'<path d="M{x + m} {y + m}L{x + cell - m} {y + cell - m}M{x + cell - m} {y + m}L{x + m} {y + cell - m}" '
                   f'stroke="#fff" stroke-width="2"/>')
    owner = {}
    for i, (piece, cells, fixed) in enumerate(pieces):
        for b in cells:
            owner[b] = i
            r, c = unbit(b)
            op = ' fill-opacity=".25"' if i in dim else ""
            out.append(f'<rect x="{x0 + c * cell}" y="{y0 + r * cell}" width="{cell}" height="{cell}" fill="{COLORS[piece]}"{op}/>')
            if fixed:
                out.append(f'<rect x="{x0 + c * cell}" y="{y0 + r * cell}" width="{cell}" height="{cell}" fill="url(#hatch)"/>')
    # piece borders
    path = []
    for b, i in owner.items():
        r, c = unbit(b)
        x, y = x0 + c * cell, y0 + r * cell
        if r == 0 or owner.get(b - 1) != i:
            path.append(f"M{x} {y}h{cell}")
        if r == HEIGHT - 1 or owner.get(b + 1) != i:
            path.append(f"M{x} {y + cell}h{cell}")
        if owner.get(b - HEIGHT) != i:
            path.append(f"M{x} {y}v{cell}")
        if owner.get(b + HEIGHT) != i:
            path.append(f"M{x + cell} {y}v{cell}")
    if path:
        out.append(f'<path d="{"".join(path)}" stroke="{LINE}" stroke-width="2" fill="none"/>')
    if letters:
        for i, (piece, cells, fixed) in enumerate(pieces):
            rc = [unbit(b) for b in cells]
            mr = sum(r for r, _ in rc) / 5
            mc = sum(c for _, c in rc) / 5
            r, c = min(rc, key=lambda p: (p[0] - mr) ** 2 + (p[1] - mc) ** 2)
            out.append(text(x0 + c * cell + cell / 2, y0 + r * cell + cell / 2 + 1,
                            piece.lower() if fixed else piece, size=round(cell * 0.45), weight="600"))
    if numbers:
        for c in range(width):
            for r in range(HEIGHT):
                out.append(text(x0 + c * cell + cell / 2, y0 + r * cell + cell / 2 + 1, c * HEIGHT + r,
                                size=round(cell * 0.36), color=TEXT2))
    for b, color in marks:
        r, c = unbit(b)
        out.append(f'<circle cx="{x0 + c * cell + cell / 2}" cy="{y0 + r * cell + cell / 2}" r="{cell * 0.2}" fill="{color}"/>')
    out.append(f'<rect x="{x0}" y="{y0}" width="{width * cell}" height="{HEIGHT * cell}" fill="none" stroke="{outline}" stroke-width="{3 if outline != LINE else 2}"/>')
    return "\n".join(out) + "\n"


def shape(x0, y0, cells, color, cell=16) -> str:
    out = []
    for r, c in cells:
        out.append(f'<rect x="{x0 + c * cell}" y="{y0 + r * cell}" width="{cell}" height="{cell}" '
                   f'fill="{color}" stroke="{LINE}" stroke-width="1"/>')
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- figures
def fig_pieces() -> None:
    body, cell, colw = [], 18, 110
    for i, name in enumerate(PIECE_NAMES):
        col, row = i % 6, i // 6
        cells = BASE_SHAPES[name]
        h = max(r for r, _ in cells) + 1
        w = max(c for _, c in cells) + 1
        x = 20 + col * colw + (colw - w * cell) / 2
        y = 20 + row * 130 + (90 - h * cell) / 2
        body.append(shape(x, y, cells, COLORS[name], cell))
        body.append(text(20 + col * colw + colw / 2, 20 + row * 130 + 105, name, size=16, weight="600"))
    save("pieces.svg", svg(20 + 6 * colw + 20, 280, "".join(body)))


def fig_orientations() -> None:
    body, cell, colw = [], 16, 80
    orients = ORIENTATIONS["F"]
    for i, o in enumerate(orients):
        x = 20 + i * colw + (colw - 3 * cell) / 2
        body.append(shape(x, 20, o, COLORS["F"], cell))
        body.append(text(20 + i * colw + colw / 2, 90, f"n° {i + 1}", size=12, color=TEXT2))
    counts = " · ".join(f"{n} {len(ORIENTATIONS[n])}" for n in PIECE_NAMES)
    body.append(text(20 + len(orients) * colw / 2, 120, f"Orientations par pièce : {counts} — total 63", size=12, color=TEXT2))
    save("orientations-f.svg", svg(40 + len(orients) * colw, 140, "".join(body)))


def fig_numbering() -> None:
    cell, w = 44, 4
    body = [board(20, 20, w, cell=cell, numbers=True)]
    body.append(text(20 + w * cell / 2, 20 + HEIGHT * cell + 22, "bit = colonne × 5 + ligne", size=13, color=TEXT2))
    save("numbering.svg", svg(40 + w * cell, 20 + HEIGHT * cell + 44, "".join(body)))


def mask_board(x0, y0, width, result, ghost=(), wrong=(), cell=30) -> str:
    """A numbered 5 x width board: ghost cells in grey, result cells in blue, wrong cells in red."""
    out = [f'<rect x="{x0}" y="{y0}" width="{width * cell}" height="{HEIGHT * cell}" fill="#fff"/>']
    for b in range(width * HEIGHT):
        r, c = unbit(b)
        x, y = x0 + c * cell, y0 + r * cell
        if b in wrong:
            out.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{RED}" fill-opacity=".75"/>')
        elif b in result:
            out.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{SERIES["python"]}" fill-opacity=".55"/>')
        elif b in ghost:
            out.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="#d9d6cf"/>')
    for c in range(width + 1):
        out.append(f'<line x1="{x0 + c * cell}" y1="{y0}" x2="{x0 + c * cell}" y2="{y0 + HEIGHT * cell}" stroke="{GRID}"/>')
    for r in range(HEIGHT + 1):
        out.append(f'<line x1="{x0}" y1="{y0 + r * cell}" x2="{x0 + width * cell}" y2="{y0 + r * cell}" stroke="{GRID}"/>')
    for b in range(width * HEIGHT):
        r, c = unbit(b)
        out.append(text(x0 + c * cell + cell / 2, y0 + r * cell + cell / 2 + 1, b, size=round(cell * 0.38),
                        color="#fff" if b in wrong else TEXT if b in result else TEXT2,
                        weight="600" if b in wrong else "normal"))
    out.append(f'<rect x="{x0}" y="{y0}" width="{width * cell}" height="{HEIGHT * cell}" fill="none" stroke="{LINE}" stroke-width="2"/>')
    return "\n".join(out) + "\n"


def fig_shifts() -> None:
    """The four shifts used for neighbours, on a 5x3 board, with the false neighbours of the 1-shifts."""
    width, cell, colw, top = 3, 30, 175, 46
    ncells = width * HEIGHT
    m = (1 << 4) | (1 << 5) | (1 << 7)
    not_row0 = ((1 << ncells) - 1) & ~sum(1 << (c * HEIGHT) for c in range(width))
    not_row4 = ((1 << ncells) - 1) & ~sum(1 << (c * HEIGHT + 4) for c in range(width))

    def cells(mask: int) -> set[int]:
        return {b for b in range(ncells) if mask >> b & 1}

    panels = [
        ("m", m, 0, ["cases 4, 5 et 7"]),
        ("m << 1", m << 1, not_row0, ["case b → b + 1 (dessous)", "5 : faux voisin de 4"]),
        ("m >> 1", m >> 1, not_row4, ["case b → b − 1 (dessus)", "4 : faux voisin de 5"]),
        ("m << 5", m << 5, 0, ["case b → b + 5", "(colonne de droite)"]),
        ("m >> 5", m >> 5, 0, ["case b → b − 5 (colonne", "de gauche) ; 4 disparaît"]),
    ]
    body = []
    for i, (title, shifted, keep, caption) in enumerate(panels):
        x = 20 + i * colw + (colw - width * cell) / 2
        res = cells(shifted)
        wrong = res - cells(keep) if keep else set()
        body.append(text(20 + i * colw + colw / 2, 24, title, size=15, weight="600"))
        body.append(mask_board(x, top, width, res - wrong if i else set(), ghost=cells(m), wrong=wrong, cell=cell))
        for j, line in enumerate(caption):
            body.append(text(20 + i * colw + colw / 2, top + HEIGHT * cell + 20 + 17 * j, line, size=12,
                             color=RED if "faux" in line else TEXT2))
    legend_y = top + HEIGHT * cell + 72
    lx = 20 + colw / 2
    for color, opacity, label in (("#d9d6cf", 1, "cases de départ (m)"), (SERIES["python"], .55, "résultat du décalage"),
                                  (RED, .75, "faux voisin, éliminé par not_row0 / not_row4")):
        body.append(f'<rect x="{lx}" y="{legend_y - 7}" width="14" height="14" fill="{color}" fill-opacity="{opacity}"/>')
        body.append(text(lx + 20, legend_y, label, size=12, color=TEXT2, anchor="start"))
        lx += 40 + 7 * len(label)
    save("shifts.svg", svg(40 + len(panels) * colw, legend_y + 20, "".join(body)))


def fig_solution_5x12() -> None:
    sol = get_solver("bitmask-prune").solve(Problem(12), limit=1).solutions[0]
    body = board(10, 10, 12, [(p.piece, p.cells, False) for p in sol], cell=36)
    save("solution-5x12.svg", svg(20 + 12 * 36, 20 + 5 * 36, body))


def fig_card() -> None:
    (g,) = generate_cards(6, seed=2024)
    pb = g.problem
    sol = get_solver("bitmask-prune").solve(pb, limit=1).solutions[0]
    fixed = {p.piece for p in pb.fixed}
    cell, w = 30, pb.width
    body = [board(20, 36, w, [(p.piece, p.cells, True) for p in pb.fixed], cell=cell)]
    body.append(text(20 + w * cell / 2, 18, f"Carte (niveau 6, réserve : {''.join(sorted(pb.allowed))})", size=13, color=TEXT2))
    x2 = 60 + w * cell
    body.append(board(x2, 36, w, [(p.piece, p.cells, p.piece in fixed) for p in sol], cell=cell, outline=GREEN))
    body.append(text(x2 + w * cell / 2, 18, "Son unique solution", size=13, color=TEXT2))
    save("card-example.svg", svg(x2 + w * cell + 20, 36 + 5 * cell + 20, "".join(body)))


def replay(cp, kinds, values, upto):
    stack = []
    for k, v in zip(kinds[:upto], values[:upto]):
        if k == PLACE:
            stack.append(v)
        elif k == REMOVE:
            stack.pop()
    return stack


def free_region(occ: int, width: int, start: int) -> list[int]:
    seen, todo = {start}, [start]
    while todo:
        b = todo.pop()
        r, c = unbit(b)
        for rr, cc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            nb = cc * HEIGHT + rr
            if 0 <= rr < HEIGHT and 0 <= cc < width and not occ >> nb & 1 and nb not in seen:
                seen.add(nb)
                todo.append(nb)
    return sorted(seen)


def fig_backtracking() -> None:
    pb = Problem(5)
    cp = compile_problem(pb)
    tr = Trace()
    get_solver("bitmask-prune").solve(pb, limit=1, trace=tr)
    kinds, values = list(tr.kinds), list(tr.values)
    n = min(len(kinds), 12)
    cell, per_row, gw, gh = 20, 6, 140, 160
    body = []
    labels = {PLACE: "pose", REMOVE: "retrait", PRUNE: "élagage", SOLUTION: "solution"}
    for i in range(1, n + 1):
        stack = replay(cp, kinds, values, i)
        k, v = kinds[i - 1], values[i - 1]
        pieces = [(cp.placements[j].piece, cp.placements[j].cells, False) for j in stack]
        occ = 0
        for j in stack:
            occ |= cp.placements[j].mask
        hl = ()
        if k == PRUNE:
            region = free_region(occ, 5, v)
            hl = region if len(region) % 5 else [v]
        what = labels[k] + (f" {cp.placements[v].piece}" if k in (PLACE, REMOVE) else "")
        x = 20 + ((i - 1) % per_row) * gw
        y = 20 + ((i - 1) // per_row) * gh
        outline = GREEN if k == SOLUTION else RED if k == PRUNE else LINE
        body.append(board(x + (gw - 20 - 5 * cell) / 2, y, 5, pieces, cell=cell, highlight=hl, outline=outline))
        body.append(text(x + (gw - 20) / 2, y + 5 * cell + 18, f"{i}. {what}", size=12,
                         color=RED if k == PRUNE else GREEN if k == SOLUTION else TEXT))
    rows = math.ceil(n / per_row)
    save("backtracking-5x5.svg", svg(20 + per_row * gw, 20 + rows * gh, "".join(body)))


def fig_pruning() -> None:
    pb = Problem(7)
    cp = compile_problem(pb)
    tr = Trace()
    get_solver("bitmask-prune").solve(pb, limit=None, trace=tr)
    kinds, values = list(tr.kinds), list(tr.values)
    stack = []
    for i, (k, v) in enumerate(zip(kinds, values)):
        if k == PLACE:
            stack.append(v)
        elif k == REMOVE:
            stack.pop()
        elif k == PRUNE:
            occ = 0
            for j in stack:
                occ |= cp.placements[j].mask
            region = free_region(occ, 7, v)
            if len(region) in (2, 3, 4) and len(stack) >= 3:
                break
    cell = 34
    pieces = [(cp.placements[j].piece, cp.placements[j].cells, False) for j in stack]
    body = board(20, 20, 7, pieces, cell=cell, highlight=region, outline=RED)
    body += text(20 + 7 * cell / 2, 20 + 5 * cell + 20, f"Région isolée de {len(region)} cases :", size=13, color=RED)
    body += text(20 + 7 * cell / 2, 20 + 5 * cell + 38, "aucune pièce de 5 cases ne peut la remplir", size=13, color=RED)
    save("pruning.svg", svg(40 + 7 * cell, 20 + 5 * cell + 56, body))


def fig_candidates() -> None:
    pb = Problem(6)
    cp = compile_problem(pb)
    sol = get_solver("bitmask").solve(pb, limit=1).solutions[0]
    placed = sorted(sol, key=lambda p: min(p.cells))[:2]
    occ = 0
    used = set()
    for p in placed:
        occ |= p.mask
        used.add(p.piece)
    k = 0
    while occ >> k & 1:
        k += 1
    cands = []
    for i in range(int(cp.offsets[k]), int(cp.offsets[k + 1])):
        pl = cp.placements[i]
        if not pl.mask & occ and pl.piece not in used:
            cands.append(pl)
    total = int(cp.offsets[k + 1] - cp.offsets[k])
    shown = cands[:8]
    cell, gw = 16, 6 * 16 + 24
    base = [(p.piece, p.cells, False) for p in placed]
    body = [board(20, 40, 6, base, cell=24, marks=[(k, RED)])]
    body.append(text(20 + 3 * 24, 20, f"Première case vide : {k}", size=13, color=TEXT2))
    x0 = 20 + 6 * 24 + 40
    body.append(text(x0, 20, f"Placements de la tranche CSR {k} ({total} au total, {len(cands)} compatibles) :",
                     size=13, color=TEXT2, anchor="start"))
    for i, pl in enumerate(shown):
        x = x0 + (i % 4) * gw
        y = 40 + (i // 4) * (5 * cell + 30)
        body.append(board(x, y, 6, base + [(pl.piece, pl.cells, False)], cell=cell, letters=False, dim=(0, 1),
                          marks=[(k, RED)]))
        body.append(text(x + 3 * cell, y + 5 * cell + 12, pl.piece, size=12))
    save("csr-candidates.svg", svg(x0 + 4 * gw + 10, 40 + 2 * (5 * cell + 30) + 10, "".join(body)))


def fig_mrv() -> None:
    """Candidates per empty cell after the first piece: first empty cell against most constrained."""
    width = 5
    pb = Problem(width)
    cp = compile_problem(pb)
    tr = Trace()
    get_solver("bitmask-mrv").solve(pb, limit=1, trace=tr)
    first = cp.placements[list(tr.values)[0]]  # the first placement is the same for bitmask
    cands = {b: [p for p in cp.placements if b in p.cells and not p.mask & first.mask and p.piece != first.piece]
             for b in range(width * HEIGHT) if b not in first.cells}
    empty = min(cands)
    mrv = min(cands, key=lambda b: (len(cands[b]), b))
    blue = SERIES["python"]

    cell, x0, y0 = 36, 20, 44
    body = [text(x0 + width * cell / 2, 22, "Candidats de chaque case vide", size=13, color=TEXT2)]
    body.append(board(x0, y0, width, [(first.piece, first.cells, False)], cell=cell))
    for b, found in cands.items():
        r, c = unbit(b)
        x, y = x0 + c * cell, y0 + r * cell
        color = GREEN if b == mrv else blue if b == empty else None
        if color:
            body.append(f'<rect x="{x + 2}" y="{y + 2}" width="{cell - 4}" height="{cell - 4}" fill="{color}" '
                        f'fill-opacity=".18" stroke="{color}" stroke-width="2.5"/>')
        body.append(text(x + cell / 2, y + cell / 2 + 1, len(found), size=14 if color else 12,
                         color=color or TEXT2, weight="700" if color else "normal"))

    small, gap = 13, 13
    sx = x0 + width * cell + 40
    row_h = 24 + HEIGHT * small + 28
    rows = [(empty, blue, "Première case vide (bitmask)"), (mrv, GREEN, "Case la plus contrainte (bitmask-mrv)")]
    for j, (b, color, title) in enumerate(rows):
        y = 22 + j * row_h
        body.append(text(sx, y, f"{title} : case {b}, {len(cands[b])} branches à explorer", size=13, color=color,
                         anchor="start", weight="600"))
        for i, p in enumerate(cands[b]):
            pieces = [(first.piece, first.cells, False), (p.piece, p.cells, False)]
            body.append(board(sx + i * (width * small + gap), y + 16, width, pieces, cell=small, letters=False,
                              dim=(0,), marks=[(b, "#ffffff")]))
            body.append(text(sx + i * (width * small + gap) + width * small / 2, y + 16 + HEIGHT * small + 12,
                             p.piece, size=11))
    most = max(len(cands[b]) for b, _, _ in rows)
    save("mrv-candidates.svg", svg(sx + most * (width * small + gap) + 10, 22 + 2 * row_h, "".join(body)))


def fig_memo() -> None:
    """Two different beginnings, one state (occ, used), hence the same completions."""
    width = 5
    starts = [(Placement("P", (0, 1, 2, 5, 6)), Placement("W", (3, 7, 8, 11, 12))),
              (Placement("W", (0, 5, 6, 11, 12)), Placement("P", (1, 2, 3, 7, 8)))]
    states = {(a.mask | b.mask, frozenset((a.piece, b.piece))) for a, b in starts}
    assert len(states) == 1, "both beginnings must lead to the same state"
    occ, used = states.pop()
    res = get_solver("bitmask").solve(Problem(width, fixed=starts[0]), limit=None, keep=100)
    grey, blue = "#c9c5bd", SERIES["python"]

    cell, x0, y0, row_h = 22, 20, 40, 180
    side = width * cell
    xs = x0 + side + 90                            # the shared state
    ys = y0 + row_h / 2
    small, gap, per_row = 15, 16, 3
    xc = xs + side + 80                            # its completions
    mid = ys + side / 2

    body = [text(x0, 20, "Deux débuts différents", size=13, color=TEXT2, anchor="start")]
    notes = [("état nouveau : on l'explore", blue), ("état déjà vu : on lit le cache", GREEN)]
    for j, (start, (note, color)) in enumerate(zip(starts, notes)):
        y = y0 + j * row_h
        body.append(board(x0, y, width, [(p.piece, p.cells, False) for p in start], cell=cell))
        body.append(text(x0, y + side + 16, f"{j + 1}. {start[0].piece} puis {start[1].piece}", size=12, anchor="start",
                         weight="600"))
        body.append(text(x0, y + side + 33, note, size=12, color=color, anchor="start"))
        body.append(arrow(x0 + side + 10, y + side / 2, xs - 10, mid + (j * 2 - 1) * 18, color))

    body.append(text(xs + side / 2, ys - 16, "Le même état", size=13, color=TEXT2))
    body.append(board(xs, ys, width, cell=cell))
    for b in range(width * HEIGHT):
        if occ >> b & 1:
            r, c = unbit(b)
            body.append(f'<rect x="{xs + c * cell + 1}" y="{ys + r * cell + 1}" width="{cell - 2}" '
                        f'height="{cell - 2}" fill="{grey}"/>')
    body.append(text(xs + side / 2, ys + side + 16, f"occ : {occ.bit_count()} cases", size=12))
    body.append(text(xs + side / 2, ys + side + 33, f"used : {', '.join(sorted(used))}", size=12))
    body.append(text(xs + side / 2, ys + side + 52, f"cache[occ, used] = {res.count}", size=13, weight="600"))
    body.append(arrow(xs + side + 12, mid, xc - 14, mid, LINE))

    step = width * small + gap
    rows = math.ceil(res.count / per_row)
    top = mid - (rows * step - gap) / 2
    body.append(text(xc, top - 16, f"Ses {res.count} complétions, cherchées une seule fois", size=13, color=TEXT2,
                     anchor="start"))
    for i, sol in enumerate(res.solutions):
        x, y = xc + (i % per_row) * step, top + (i // per_row) * step
        body.append(board(x, y, width, [(p.piece, p.cells, False) for p in sol if p.piece not in used], cell=small))
        for b in range(width * HEIGHT):
            if occ >> b & 1:
                r, c = unbit(b)
                body.append(f'<rect x="{x + c * small + 1}" y="{y + r * small + 1}" width="{small - 2}" '
                            f'height="{small - 2}" fill="{grey}"/>')
    save("memo-state.svg", svg(max(xc + per_row * step, xc + 310), y0 + 2 * row_h - 10, "".join(body)))


def fig_dancing_links() -> None:
    """A node removed from a doubly linked list, then put back; the arrows are read in L and R."""
    names = ["a", "x", "b"]
    x = 1
    L, R = [2, 0, 1], [1, 2, 0]  # circular list a <-> x <-> b
    states = [(L[:], R[:])]
    L[R[x]] = L[x]  # remove
    R[L[x]] = R[x]
    states.append((L[:], R[:]))
    L[R[x]] = x  # restore
    R[L[x]] = x
    states.append((L[:], R[:]))
    assert states[0] == states[2], "restoring must give back the initial list"

    steps = [("1. x est dans la liste", ["chaque nœud connaît", "ses deux voisins"], LINE),
             ("2. On retire x", ["L[R[x]] = L[x]", "R[L[x]] = R[x]"], RED),
             ("3. On remet x", ["L[R[x]] = x", "R[L[x]] = x"], GREEN)]
    nw, nh, dx, panel, y0 = 38, 32, 86, 262, 72
    body = []
    for s, ((left, right), (title, lines, color)) in enumerate(zip(states, steps)):
        ox = 20 + s * panel
        mid = ox + nw / 2 + dx
        out = right[left[x]] != x  # x is no longer reachable
        pos = [(ox + nw / 2 + i * dx, y0 + (62 if i == x and out else 0)) for i in range(3)]
        prev = states[s - 1] if s else (left, right)
        body.append(text(mid, 22, title, size=14, color=color, weight="600"))
        for n in range(3):
            for table, old, side in ((right, prev[1], 1), (left, prev[0], -1)):
                t = table[n]
                if (t - n) * side < 0:
                    continue  # link closing the ring, not drawn
                (x1, y1), (x2, y2) = pos[n], pos[t]
                c = color if t != old[n] else TEXT2 if n == x and out else LINE
                if n == x and out:  # its own pointers are untouched
                    body.append(arrow(x1 + side * nw / 2, y1 - 6, x2 - side * 4, y2 + nh / 2 + 2, c, dashed=True))
                else:
                    body.append(arrow(x1 + side * (nw / 2 + 2), y1 - side * 7, x2 - side * (nw / 2 + 2), y2 - side * 7, c))
        for i, (px, py) in enumerate(pos):
            gone = i == x and out
            fill = "#ffffff" if gone else "#d9e8fa" if i == x else "#f1efea"
            body.append(f'<rect x="{px - nw / 2}" y="{py - nh / 2}" width="{nw}" height="{nh}" rx="5" fill="{fill}" '
                        f'stroke="{TEXT2 if gone else LINE}" stroke-width="2"{" stroke-dasharray=" + chr(34) + "4 3" + chr(34) if gone else ""}/>')
            body.append(text(px, py + 1, names[i], size=15, weight="600", color=TEXT2 if gone else TEXT))
        for j, line in enumerate(lines):
            body.append(text(mid, y0 + 104 + j * 19, line, size=13, color=color if s else TEXT2))
    save("dancing-links.svg", svg(20 + 3 * panel - 10, y0 + 142, "".join(body)))


class ToyLinks:
    """Dancing links of a toy matrix, built and covered like in solvers/py_dlx.py."""

    primary = ["case 0", "case 1", "case 2"]
    secondary = ["pièce P", "pièce Q"]
    rows = [(1, 3, 4), (1, 2, 4), (2, 5), (3, 5)]  # columns of each placement

    def __init__(self) -> None:
        n_prim = len(self.primary)
        self.n_cols = n = 1 + n_prim + len(self.secondary)  # 0 = root
        self.L, self.R, self.U, self.D, self.C = (list(range(n)) for _ in range(5))
        self.S, self.ROW = [0] * n, [-1] * n
        for j in range(n_prim + 1):  # ring of the primary columns only
            self.L[j] = j - 1 if j else n_prim
            self.R[j] = j + 1 if j < n_prim else 0
        for i, cols in enumerate(self.rows):
            first = len(self.L)
            for k, col in enumerate(cols):
                x = first + k
                self.L.append(first + (k - 1) % len(cols))
                self.R.append(first + (k + 1) % len(cols))
                self.U.append(self.U[col])
                self.D.append(col)
                self.C.append(col)
                self.ROW.append(i)
                self.D[self.U[col]] = x
                self.U[col] = x
                self.S[col] += 1

    def cover(self, c: int) -> None:
        L, R, U, D = self.L, self.R, self.U, self.D
        L[R[c]], R[L[c]] = L[c], R[c]
        i = D[c]
        while i != c:
            j = R[i]
            while j != i:
                U[D[j]], D[U[j]] = U[j], D[j]
                self.S[self.C[j]] -= 1
                j = R[j]
            i = D[i]

    def reachable(self) -> set[int]:
        """Root, headers still in play and the nodes still linked below them."""
        seen, h = {0}, self.R[0]
        heads = list(range(1 + len(self.primary), self.n_cols))
        while h:
            heads.append(h)
            h = self.R[h]
        for h in heads:
            seen.add(h)
            x = self.D[h]
            while x != h:
                seen.add(x)
                x = self.D[x]
        return seen


def draw_links(t: ToyLinks, focus: int | None = None, colors=(), before: list[int] | None = None) -> str:
    """The grid of nodes. focus: node whose L, R, U, D arrows take the four colors."""
    nw, nh, y0 = 36, 26, 62
    alive = t.reachable()

    def at(n: int) -> tuple[float, float]:
        c = t.C[n]
        return 150 + c * 76 + (22 if c > len(t.primary) else 0), y0 + (t.ROW[n] + 1) * 56

    body = [text(at(0)[0], y0 - 30, "racine", size=12, color=TEXT2)]
    for c, name in enumerate(t.primary + t.secondary, start=1):
        x = at(c)[0]
        body.append(text(x, y0 - 30, name, size=12, color=TEXT if c in alive else "#b5b1a9"))
        s = f"S = {t.S[c]}"
        changed = before is not None and before[c] != t.S[c]
        if changed:
            s = f"S : {before[c]} → {t.S[c]}"
        body.append(text(x, y0 + (len(t.rows) + 1) * 56 - 14, s, size=12, color=RED if changed else TEXT2,
                         weight="600" if changed else "normal"))
    for i in range(len(t.rows)):
        body.append(text(20, y0 + (i + 1) * 56, f"placement {i}", size=12, color=TEXT2, anchor="start"))
    for n in range(len(t.L)):
        x1, y1 = at(n)
        for k, (table, ux, uy) in enumerate(((t.L, -1, 0), (t.R, 1, 0), (t.U, 0, -1), (t.D, 0, 1))):
            m = table[n]
            x2, y2 = at(m)
            if n not in alive or m not in alive or (x2 - x1) * ux + (y2 - y1) * uy <= 0:
                continue  # removed node, or link closing a ring: not drawn
            color = colors[k] if n == focus else "#aaa69e"
            ox, oy = (0, -5 * ux) if ux else (5 * uy, 0)  # the two directions side by side
            ex, ey = (nw / 2 + 1) * ux, (nh / 2 + 1) * uy
            body.append(arrow(x1 + ex + ox, y1 + ey + oy, x2 - ex + ox, y2 - ey + oy, color))
    for n in range(len(t.L)):
        x, y = at(n)
        on = n in alive
        fill = "#ffe9a8" if n == focus else "#ffffff" if not on else "#d9e8fa" if n < t.n_cols else "#f1efea"
        dash = "" if on else ' stroke-dasharray="4 3"'
        body.append(f'<rect x="{x - nw / 2}" y="{y - nh / 2}" width="{nw}" height="{nh}" rx="5" fill="{fill}" '
                    f'stroke="{LINE if on else "#b5b1a9"}" stroke-width="{2.5 if n == focus else 1.5}"{dash}/>')
        body.append(text(x, y + 1, n, size=13, weight="600", color=TEXT if on else "#b5b1a9"))
    return "".join(body)


def fig_dlx_links() -> None:
    t = ToyLinks()
    n = 7
    c = t.C[n]
    colors = [SERIES["clingo"], SERIES["python"], SERIES["ortools"], GREEN]
    body = [draw_links(t, focus=n, colors=colors)]
    x = 610
    body.append(text(x, 62, f"Le nœud {n}", size=14, anchor="start", weight="600"))
    lines = [(f"L[{n}] = {t.L[n]}", "à gauche", colors[0]), (f"R[{n}] = {t.R[n]}", "à droite", colors[1]),
             (f"U[{n}] = {t.U[n]}", "au-dessus", colors[2]), (f"D[{n}] = {t.D[n]}", "en dessous", colors[3]),
             (f"C[{n}] = {c}", "sa colonne", TEXT), (f"ROW[{n}] = {t.ROW[n]}", "son placement", TEXT)]
    for i, (code, what, color) in enumerate(lines):
        y = 92 + i * 26
        body.append(text(x, y, code, size=13, color=color, anchor="start", weight="600"))
        body.append(text(x + 86, y, what, size=12, color=TEXT2, anchor="start"))
    body.append(text(x, 92 + 6 * 26 + 14, f"S[{c}] = {t.S[c]}", size=13, anchor="start", weight="600"))
    body.append(text(x + 86, 92 + 6 * 26 + 14, f"taille de la colonne {c}", size=12, color=TEXT2, anchor="start"))
    save("dlx-links.svg", svg(830, 350, "".join(body)))

    before = t.S[:]
    t.cover(1)
    save("dlx-cover.svg", svg(600, 350, draw_links(t, before=before)))


def fig_clingo() -> None:
    """The real search of clingo for a first solution on the free 5x5 board, choice by choice."""
    from pentomino_solver.solvers import asp

    if not asp.HAVE_CLINGO:
        print("skipped clingo-search.svg: clingo is not installed (uv sync --group asp)")
        return
    import clingo

    width = 5
    pb = Problem(width)
    cp = compile_problem(pb)

    class Recorder:
        """Propagator that only watches the search: choices, then what clingo sets true or false."""

        def init(self, init) -> None:
            self.of_literal: dict[int, int] = {}
            self.steps: list[dict] = []
            for atom in init.symbolic_atoms.by_signature("place", 1):
                lit = init.solver_literal(atom.literal)
                self.of_literal[lit] = atom.symbol.arguments[0].number
                init.add_watch(lit)
                init.add_watch(-lit)

        def decide(self, thread_id, assignment, fallback) -> int:
            self.steps.append({"choice": self.of_literal[fallback], "true": [], "false": []})
            return fallback

        def propagate(self, control, changes) -> None:
            for lit in changes:
                self.steps[-1]["true" if lit > 0 else "false"].append(self.of_literal[abs(lit)])

    rec = Recorder()
    ctl = clingo.Control(["1", *asp.OPTIONS])
    ctl.add("base", [], asp.facts(cp) + "\n" + asp.program())
    ctl.ground([("base", [])])
    ctl.register_propagator(rec)
    ctl.solve()
    assert len(rec.steps) == get_solver("asp").solve(pb, limit=1).nodes, "watching must not change the search"

    cell, gw, gh, per_row = 26, 186, 228, 4
    body, placed, left = [], [], len(cp.placements)
    for n, step in enumerate(rec.steps):
        x, y = 24 + (n % per_row) * gw, 44 + (n // per_row) * gh
        mid = x + width * cell / 2
        choice = cp.placements[step["choice"]]
        conflict = step["choice"] not in step["true"]
        left -= len(step["true"]) + len(step["false"])
        if conflict:
            assert step["false"] == [step["choice"]], "a conflict only rules out the tried placement here"
            shown = placed + [choice]
        else:
            placed += [cp.placements[i] for i in sorted(step["true"], key=lambda i: i != step["choice"])]
            shown = placed
        occ = sum(p.mask for p in shown)
        used = {p.piece for p in shown}
        solved = occ == cp.full
        dead = [b for b in range(width * HEIGHT) if not occ >> b & 1 and not any(
            p.mask >> b & 1 and not p.mask & occ and p.piece not in used for p in cp.placements)]
        color = RED if conflict else GREEN if solved else LINE
        body.append(text(mid, y - 20, f"Choix {n + 1} : {choice.piece}", size=13, weight="600", color=color))
        body.append(board(x, y, width, [(p.piece, p.cells, False) for p in shown], cell=cell,
                          highlight=dead if conflict else (), outline=color))
        deduced = [cp.placements[i].piece for i in step["true"] if i != step["choice"]]
        if conflict:
            notes = [f"conflit : ce {choice.piece} est exclu"]
        elif solved:
            notes = [f"{', '.join(deduced)} déduit : solution"]
        else:
            notes = [f"{len(step['false'])} placements exclus"]
        notes.append(f"{left} encore possibles" if left else "plus rien à décider")
        for j, note in enumerate(notes):
            body.append(text(mid, y + HEIGHT * cell + 18 + j * 18, note, size=12, color=TEXT2 if j else color))
    rows = math.ceil(len(rec.steps) / per_row)
    save("clingo-search.svg", svg(24 + per_row * gw - 32, 20 + rows * gh, "".join(body)))


def fig_cpsat() -> None:
    """Solutions found against CP-SAT's branches (5x6, all solutions): where its effort goes."""
    from pentomino_solver.solvers import cpsat

    if not cpsat.HAVE_ORTOOLS:
        print("skipped cpsat-branches.svg: OR-Tools is not installed (uv sync --group cpsat)")
        return
    width = 6
    pb = Problem(width)
    model, _ = cpsat._build_model(compile_problem(pb))
    solver = cpsat._build_solver(None)

    class Recorder(cpsat.cp_model.CpSolverSolutionCallback):
        def __init__(self) -> None:
            super().__init__()
            self.at: list[int] = []  # branches counted when each solution is found

        def on_solution_callback(self) -> None:
            self.at.append(self.num_branches)

    rec = Recorder()
    solver.solve(model, rec)
    at, total = rec.at, solver.num_branches
    assert total == get_solver("cpsat").solve(pb, limit=None, keep=0).nodes
    jump = max(range(1, len(at)), key=lambda i: at[i] - at[i - 1])  # the longest wait between two solutions

    left, top, pw, ph = 64, 66, 620, 220
    xmax, ymax = math.ceil(total / 20000) * 20000, math.ceil(len(at) / 500) * 500
    px = lambda v: left + v / xmax * pw  # noqa: E731
    py = lambda v: top + ph - v / ymax * ph  # noqa: E731
    num = lambda v: f"{v:,}".replace(",", " ")  # noqa: E731
    blue, violet, orange = SERIES["python"], SERIES["clingo"], SERIES["numba"]
    body = [text(left, 18, f"Solutions trouvées selon les branches comptées (5×{width}, toutes les solutions)", size=14,
                 anchor="start", weight="600")]
    for a, b, color in ((0, at[0], violet), (at[jump - 1], at[jump], orange)):
        body.append(f'<rect x="{px(a):.1f}" y="{top}" width="{px(b) - px(a):.1f}" height="{ph}" fill="{color}" fill-opacity=".14"/>')
    for v in range(0, ymax + 1, 500):
        body.append(f'<line x1="{left}" y1="{py(v)}" x2="{left + pw}" y2="{py(v)}" stroke="{GRID}"/>')
        body.append(text(left - 8, py(v), num(v), size=10, color=TEXT2, anchor="end"))
    for v in range(0, xmax + 1, 20000):
        body.append(text(px(v), top + ph + 14, num(v), size=10, color=TEXT2))
    body.append(text(left + pw / 2, top + ph + 34, "branches comptées par CP-SAT", size=11, color=TEXT2))
    points = [(0, 0), (at[0], 0)]
    for i in range(1, len(at) + 1):
        if i in (1, jump, jump + 1, len(at)) or i % 20 == 0:
            points.append((at[i - 1], i))
    line = " ".join(f"{px(a):.1f},{py(b):.1f}" for a, b in points)
    body.append(f'<polyline points="{line}" fill="none" stroke="{blue}" stroke-width="2.5" stroke-linejoin="round"/>')
    pct = lambda v: f"{100 * v / total:.0f} %"  # noqa: E731
    before, wait = at[0], at[jump] - at[jump - 1]
    body.append(text(left, 46, f"avant la 1re solution : {pct(before)}", size=12, color=violet, anchor="start", weight="600"))
    mid = (px(at[jump - 1]) + px(at[jump])) / 2
    body.append(text(mid, py(ymax * 0.62), f"simplification en cours de recherche : {pct(wait)}", size=12, color=orange,
                     weight="600"))
    body.append(text(mid, py(ymax * 0.62) + 18, f"aucune solution pendant {num(wait)} branches", size=12, color=TEXT2))
    body.append(text(left + pw, 46, f"énumération des solutions (parties montantes) : {pct(total - before - wait)}", size=12,
                     color=blue, anchor="end", weight="600"))
    save("cpsat-branches.svg", svg(left + pw + 36, top + ph + 50, "".join(body)))


def fig_dlx_matrix() -> None:
    from itertools import combinations

    # the 3-piece pool that tiles 5x3 with the smallest matrix
    best = None
    for trio in combinations(PIECE_NAMES, 3):
        cand = Problem(3, allowed=frozenset(trio))
        if get_solver("bitmask").solve(cand, limit=1).count:
            size = len(compile_problem(cand).placements)
            if best is None or size < best[0]:
                best = (size, cand)
    pb = best[1]
    cp = compile_problem(pb)
    sol = get_solver("dlx").solve(pb, limit=1).solutions[0]
    sol_set = set(sol)
    pieces = sorted(pb.pool)
    cols = [str(b) for b in range(cp.ncells)] + pieces
    cw, rh, left, top = 20, 16, 70, 40
    body = []
    for j, name in enumerate(cols):
        x = left + j * cw + cw / 2
        body.append(text(x, top - 12, name, size=10, color=TEXT if j >= cp.ncells else TEXT2,
                         weight="600" if j >= cp.ncells else "normal"))
    xsep = left + cp.ncells * cw
    body.append(f'<line x1="{xsep}" y1="{top - 24}" x2="{xsep}" y2="{top + len(cp.placements) * rh}" stroke="{TEXT2}" stroke-dasharray="3 3"/>')
    for i, pl in enumerate(cp.placements):
        y = top + i * rh
        chosen = pl in sol_set
        if chosen:
            body.append(f'<rect x="{left - 60}" y="{y}" width="{60 + len(cols) * cw}" height="{rh}" fill="{GREEN}" fill-opacity=".14"/>')
        body.append(text(left - 8, y + rh / 2, f"{pl.piece}{i}", size=10, color=TEXT if chosen else TEXT2, anchor="end"))
        for b in pl.cells:
            body.append(f'<rect x="{left + b * cw + 4}" y="{y + 3}" width="{cw - 8}" height="{rh - 6}" rx="2" fill="{COLORS[pl.piece]}"/>')
        j = cp.ncells + pieces.index(pl.piece)
        body.append(f'<rect x="{left + j * cw + 4}" y="{y + 3}" width="{cw - 8}" height="{rh - 6}" rx="2" fill="{COLORS[pl.piece]}"/>')
    h = top + len(cp.placements) * rh + 48
    body.append(text(left - 60, h - 30, "Colonnes : 15 cases (exactement une fois) + 3 pièces.", size=12, color=TEXT2, anchor="start"))
    body.append(text(left - 60, h - 12, "Lignes sur fond vert : une solution.", size=12, color=TEXT2, anchor="start"))
    save("dlx-matrix.svg", svg(left + len(cols) * cw + 20, h, "".join(body)))


def bar_chart(name: str, title: str, rows: list[dict]) -> None:
    """Horizontal bars, log time axis, colour = backend kind (legend + table in the page)."""
    rows = sorted(rows, key=lambda r: r["seconds"])
    left, top, bw, bh, gap = 140, 50, 480, 18, 8
    # start at least a factor 2 below the fastest solver, so that its bar stays visible
    lo = 10 ** math.floor(math.log10(min(r["seconds"] for r in rows) / 2))
    hi = 10 ** math.ceil(math.log10(max(r["seconds"] for r in rows)))
    span = math.log10(hi) - math.log10(lo)
    x = lambda s: left + (math.log10(s) - math.log10(lo)) / span * bw  # noqa: E731
    h = top + len(rows) * (bh + gap) + 40
    body = [text(left, 18, title, size=14, anchor="start", weight="600")]
    kinds = [k for k in SERIES if any(r["kind"] == k for r in rows)]
    lx = left
    for k in kinds:
        body.append(f'<rect x="{lx}" y="30" width="10" height="10" rx="2" fill="{SERIES[k]}"/>')
        body.append(text(lx + 14, 35.5, k, size=11, color=TEXT2, anchor="start"))
        lx += 70
    e = math.log10(lo)
    while e <= math.log10(hi) + 1e-9:
        s = 10 ** e
        gx = x(s)
        label = f"{s * 1000:g} ms" if s < 1 else f"{s:g} s"
        body.append(f'<line x1="{gx}" y1="{top - 4}" x2="{gx}" y2="{h - 34}" stroke="{GRID}"/>')
        body.append(text(gx, h - 22, label, size=10, color=TEXT2))
        e += 1
    for i, r in enumerate(rows):
        y = top + i * (bh + gap)
        body.append(text(left - 8, y + bh / 2, r["solver"], size=12, anchor="end"))
        w = max(2, x(r["seconds"]) - left)
        body.append(f'<rect x="{left}" y="{y}" width="{w:.1f}" height="{bh}" rx="3" fill="{SERIES[r["kind"]]}"><title>{r["solver"]} : {r["seconds"]:.3f} s</title></rect>')
        s = r["seconds"]
        label = f"{s * 1000:.1f} ms" if s < 1 else f"{s:.2f} s"
        body.append(text(left + w + 6, y + bh / 2, label, size=11, color=TEXT, anchor="start"))
    save(name, svg(left + bw + 80, h, "".join(body)))


def depth_chart(depth: dict[str, list[int]]) -> None:
    names = ["bitmask", "bitmask-prune"]
    colors = {"bitmask": SERIES["python"], "bitmask-prune": SERIES["numba"]}
    n = len(depth[names[0]])
    left, top, ph, gw = 70, 50, 220, 64
    vmax = max(max(v) for v in depth.values())
    step = 10 ** math.floor(math.log10(vmax))
    ymax = math.ceil(vmax / step) * step
    y = lambda v: top + ph - v / ymax * ph  # noqa: E731
    body = [text(left, 18, "Placements essayés par profondeur (5×7, toutes les solutions)", size=14, anchor="start", weight="600")]
    lx = left
    for nm in names:
        body.append(f'<rect x="{lx}" y="30" width="10" height="10" rx="2" fill="{colors[nm]}"/>')
        body.append(text(lx + 14, 35.5, nm, size=11, color=TEXT2, anchor="start"))
        lx += 110
    t = 0
    while t <= ymax:
        body.append(f'<line x1="{left}" y1="{y(t)}" x2="{left + n * gw}" y2="{y(t)}" stroke="{GRID}"/>')
        body.append(text(left - 8, y(t), f"{t:,}".replace(",", " "), size=10, color=TEXT2, anchor="end"))
        t += step
    bw = 22
    for d in range(n):
        for j, nm in enumerate(names):
            v = depth[nm][d]
            bx = left + d * gw + 9 + j * (bw + 2)
            body.append(f'<rect x="{bx}" y="{y(v):.1f}" width="{bw}" height="{max(1, top + ph - y(v)):.1f}" rx="3" fill="{colors[nm]}"><title>{nm}, profondeur {d + 1} : {v}</title></rect>')
        body.append(text(left + d * gw + gw / 2, top + ph + 14, d + 1, size=11, color=TEXT2))
    body.append(text(left + n * gw / 2, top + ph + 34, "profondeur (nombre de pièces déjà posées + 1)", size=11, color=TEXT2))
    save("depth-5x7.svg", svg(left + n * gw + 20, top + ph + 50, "".join(body)))


def charts() -> None:
    if not DATA.exists():
        print("no bench data: run docs/scripts/bench.py first")
        return
    data = json.loads(DATA.read_text(encoding="utf-8"))
    for width in (7, 12):
        rows = [r for r in data["runs"] if r["width"] == width]
        bar_chart(f"bench-5x{width}.svg", f"Toutes les solutions du plateau 5×{width} (échelle log)", rows)
    depth_chart(data["depth_5x7"])


if __name__ == "__main__":
    fig_pieces()
    fig_orientations()
    fig_numbering()
    fig_shifts()
    fig_solution_5x12()
    fig_card()
    fig_backtracking()
    fig_pruning()
    fig_candidates()
    fig_mrv()
    fig_memo()
    fig_dlx_matrix()
    fig_dlx_links()
    fig_dancing_links()
    fig_clingo()
    fig_cpsat()
    charts()
