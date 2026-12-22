"""HTTP API and static files of the web interface.

The browser only talks JSON; problems are exchanged as
``{"width": int, "fixed": [{"piece": "F", "cells": [bits...]}], "allowed": [...] | null}``
with the same column-first cell numbering as the Python code (bit = c * 5 + r).
"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..cards import Card, parse_card, parse_cards
from ..generator import (
    CARD_EFFORT_UNIT, MAX_LEVEL, MIN_LEVEL, GenerationError, format_card, generate_cards,
)
from ..pieces import HEIGHT, MAX_WIDTH, ORIENTATIONS, PIECE_NAMES
from ..problem import Placement, Problem
from ..solvers import REGISTRY, get_solver
from ..solvers.base import EFFORT_UNITS
from ..trace import DEFAULT_MAX_EVENTS, Trace

STATIC_DIR = Path(__file__).parent / "static"
DEFAULT_PYTHON_MAX_NODES = 2_000_000
MAX_KEPT_SOLUTIONS = 200
CARD_FILE_RE = re.compile(r"^[\w\- .]+\.txt$")


class PieceIn(BaseModel):
    piece: str
    cells: list[int]


class ProblemIn(BaseModel):
    width: int
    fixed: list[PieceIn] = []
    allowed: list[str] | None = None

    def to_problem(self) -> Problem:
        try:
            fixed = tuple(Placement(p.piece, tuple(sorted(p.cells))) for p in self.fixed)
            allowed = None if self.allowed is None else frozenset(self.allowed)
            return Problem(self.width, fixed, allowed)
        except ValueError as e:
            raise HTTPException(400, f"invalid problem: {e}") from e


class SolveIn(BaseModel):
    problem: ProblemIn
    solver: str
    limit: int = Field(1, ge=0)  # 0 = all solutions
    max_nodes: int | None = Field(None, ge=1)
    trace: bool = True
    max_events: int = Field(DEFAULT_MAX_EVENTS, ge=1, le=5_000_000)


class BenchIn(BaseModel):
    problem: ProblemIn
    solvers: list[str] | None = None
    all_solutions: bool = False
    max_nodes: int | None = Field(DEFAULT_PYTHON_MAX_NODES, ge=1)


class GenerateIn(BaseModel):
    level: int = Field(ge=MIN_LEVEL, le=MAX_LEVEL)
    width: int | None = None
    count: int = Field(1, ge=1, le=20)
    seed: int | None = None
    free_pool: bool = False
    allow_multiple: bool = False


class CardIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    problem: ProblemIn


class SaveCardIn(CardIn):
    file: str


def problem_to_dict(problem: Problem) -> dict:
    return {
        "width": problem.width,
        "fixed": [{"piece": p.piece, "cells": list(p.cells)} for p in problem.fixed],
        "allowed": None if problem.allowed is None else sorted(problem.allowed),
    }


def solution_to_list(solution) -> list[dict]:
    return [{"piece": p.piece, "cells": list(p.cells)} for p in solution]


def solver_info(name: str) -> dict:
    cls = REGISTRY[name]
    ok, why = cls.available()
    return {
        "name": name,
        "kind": cls.kind,
        "description": cls.description,
        "available": ok,
        "reason": why,
        "supports_trace": cls.supports_trace,
        "effort_unit": cls.effort_unit,
        "effort_label": EFFORT_UNITS[cls.effort_unit],
    }


def _get_solver(name: str):
    try:
        return get_solver(name)
    except (KeyError, RuntimeError) as e:
        raise HTTPException(400, str(e)) from e


def create_app(cards_dir: str | Path = "cards") -> FastAPI:
    cards_path = Path(cards_dir)
    app = FastAPI(title="Pentomino Solver", docs_url="/api/docs", redoc_url=None)

    @app.middleware("http")
    async def no_cache(request, call_next):
        # Local tool: always serve the current files (avoids stale JS/CSS after an update).
        response = await call_next(request)
        if not request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/api/meta")
    def meta() -> dict:
        return {
            "height": HEIGHT,
            "max_width": MAX_WIDTH,
            "pieces": list(PIECE_NAMES),
            "orientations": {n: [list(map(list, o)) for o in ORIENTATIONS[n]] for n in PIECE_NAMES},
            "solvers": [solver_info(n) for n in REGISTRY],
            "effort_units": EFFORT_UNITS,
            "levels": [MIN_LEVEL, MAX_LEVEL],
            "default_python_max_nodes": DEFAULT_PYTHON_MAX_NODES,
            "default_max_events": DEFAULT_MAX_EVENTS,
            "cards_dir": str(cards_path),
        }

    @app.get("/api/cards")
    def list_cards() -> list[dict]:
        files = sorted(cards_path.glob("*.txt")) if cards_path.is_dir() else []
        out = []
        for f in files:
            entry: dict = {"file": f.name, "cards": []}
            try:
                for c in parse_cards(f.read_text(encoding="utf-8")):
                    entry["cards"].append({"name": c.name, "problem": problem_to_dict(c.problem)})
            except ValueError as e:
                entry["error"] = str(e)
            out.append(entry)
        return out

    @app.post("/api/solve")
    def solve(req: SolveIn) -> dict:
        problem = req.problem.to_problem()
        solver = _get_solver(req.solver)
        max_nodes = req.max_nodes
        trace = Trace(req.max_events) if req.trace and solver.supports_trace else None
        limit = None if req.limit == 0 else req.limit
        keep = MAX_KEPT_SOLUTIONS if limit is None else min(limit, MAX_KEPT_SOLUTIONS)
        res = solver.solve(problem, limit=limit, keep=keep, max_nodes=max_nodes, trace=trace)
        return {
            "solver": solver.name,
            "result": {
                "count": res.count,
                "nodes": res.nodes,
                "effort_unit": solver.effort_unit,
                "seconds": res.seconds,
                "exhausted": res.exhausted,
                "kept": len(res.solutions),
            },
            "solutions": [solution_to_list(s) for s in res.solutions],
            "trace": None if trace is None else trace.to_dict(problem, solver.name, res),
        }

    @app.post("/api/bench")
    def bench(req: BenchIn) -> list[dict]:
        problem = req.problem.to_problem()
        names = req.solvers or [n for n, c in REGISTRY.items() if c.available()[0]]
        rows = []
        for name in names:
            solver = _get_solver(name)
            solver.warmup()
            res = solver.solve(
                problem, limit=None if req.all_solutions else 1, keep=0, max_nodes=req.max_nodes,
            )
            rows.append({
                "solver": name, "kind": solver.kind, "count": res.count, "nodes": res.nodes,
                "effort_unit": solver.effort_unit, "seconds": res.seconds, "exhausted": res.exhausted,
            })
        return rows

    @app.post("/api/generate")
    def generate(req: GenerateIn) -> list[dict]:
        try:
            gen = generate_cards(
                req.level, req.count, req.width, seed=req.seed,
                free_pool=req.free_pool, allow_multiple=req.allow_multiple,
            )
        except (ValueError, GenerationError) as e:
            raise HTTPException(400, str(e)) from e
        return [
            {
                "name": g.card.name, "level": g.level, "seed": g.seed, "solutions": g.solutions,
                "nodes": g.nodes, "effort_unit": CARD_EFFORT_UNIT, "attempts": g.attempts, "solver": g.solver,
                "problem": problem_to_dict(g.problem), "text": g.to_text(),
            }
            for g in gen
        ]

    @app.post("/api/cards/format")
    def format_one(req: CardIn) -> dict:
        card = Card(req.name, req.problem.to_problem())
        return {"text": format_card(card)}

    @app.post("/api/cards/save")
    def save(req: SaveCardIn) -> dict:
        if not CARD_FILE_RE.match(req.file) or req.file.startswith("."):
            raise HTTPException(400, "file name must look like 'my-cards.txt' (letters, digits, - _ . space)")
        card = Card(req.name, req.problem.to_problem())
        text = format_card(card)
        parse_card(text)  # sanity check: the file stays readable
        cards_path.mkdir(parents=True, exist_ok=True)
        target = cards_path / req.file
        with open(target, "a", encoding="utf-8", newline="\n") as f:
            if f.tell() > 0:
                f.write("---\n")
            f.write(text)
        return {"file": req.file, "text": text}

    return app
