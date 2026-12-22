"""Challenge cards: text format and loading.

Card format (several cards separated by a ``---`` line):

    name: Exemple
    use: ILNPT          (optional: pieces of the pool; otherwise free choice)
    . . . . . .
    . F F . . .         5 rows; "." = empty, a letter = cell of a placed piece
    F F . . . .
    . F . . . .
    . . . . . .
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .pieces import HEIGHT
from .problem import Problem


@dataclass(frozen=True)
class Card:
    name: str
    problem: Problem


def parse_card(text: str, default_name: str = "carte") -> Card:
    name, use, rows = default_name, None, []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.lower().startswith("name:"):
            name = line.split(":", 1)[1].strip()
        elif line.lower().startswith("use:"):
            use = line.split(":", 1)[1].replace(" ", "").upper() or None
        else:
            rows.append(line.replace(" ", "").replace("_", "."))
    if len(rows) != HEIGHT:
        raise ValueError(f"card {name!r}: expected {HEIGHT} rows, found {len(rows)}")
    return Card(name, Problem.from_rows(rows, use))


def parse_cards(text: str) -> list[Card]:
    blocks = [b for b in text.split("\n---") if b.strip().strip("-")]
    return [parse_card(b, f"carte {i + 1}") for i, b in enumerate(blocks)]


def load_cards(path: str | Path) -> list[Card]:
    return parse_cards(Path(path).read_text(encoding="utf-8"))
