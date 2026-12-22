import pytest
from fastapi.testclient import TestClient

from pentomino_solver import load_cards
from pentomino_solver.web import create_app
from pentomino_solver.web.app import problem_to_dict

from test_pentomino import CARDS


@pytest.fixture
def client(tmp_path):
    cards_dir = tmp_path / "cards"
    cards_dir.mkdir()
    (cards_dir / "exemples.txt").write_text(CARDS.read_text(encoding="utf-8"), encoding="utf-8")
    return TestClient(create_app(cards_dir))


FREE5 = {"width": 5, "fixed": [], "allowed": None}


def test_index_and_static(client):
    assert "Pentomino Solver" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/style.css").status_code == 200


def test_meta(client):
    m = client.get("/api/meta").json()
    assert m["height"] == 5 and len(m["pieces"]) == 12
    assert sum(len(o) for o in m["orientations"].values()) == 63
    names = {s["name"]: s for s in m["solvers"]}
    assert names["bitmask-prune"]["supports_trace"] and not names["numba-bitmask"]["supports_trace"]
    assert names["dlx"]["effort_unit"] == "placements"
    assert names["dlx"]["effort_label"] == "placements essayés"
    assert m["effort_units"]["placements"] == "placements essayés"


def test_cards_listing(client):
    files = client.get("/api/cards").json()
    assert files[0]["file"] == "exemples.txt"
    assert [c["name"] for c in files[0]["cards"]] == [c.name for c in load_cards(CARDS)]


def test_solve_with_trace(client):
    r = client.post("/api/solve", json={"problem": FREE5, "solver": "bitmask-prune", "limit": 0}).json()
    assert r["result"]["count"] > 0
    tr = r["trace"]
    assert tr is not None and not tr["truncated"]
    assert sum(1 for k, _ in tr["events"] if k == 3) == r["result"]["count"]
    assert len(r["solutions"]) == min(r["result"]["count"], 200)
    assert r["result"]["effort_unit"] == "placements"


def test_solve_without_trace_for_compiled_solvers(client):
    r = client.post("/api/solve", json={"problem": FREE5, "solver": "numba-bitmask-prune", "limit": 2}).json()
    assert r["trace"] is None and r["result"]["count"] == 2 and len(r["solutions"]) == 2


def test_solve_card_problem_and_cap(client):
    card = load_cards(CARDS)[1]
    body = {"problem": problem_to_dict(card.problem), "solver": "dlx", "limit": 0, "max_nodes": 5}
    r = client.post("/api/solve", json=body).json()
    assert r["result"]["nodes"] <= 5 and not r["result"]["exhausted"]


@pytest.mark.parametrize("problem,solver", [
    ({"width": 13}, "bitmask"),
    ({"width": 5, "fixed": [{"piece": "F", "cells": [0, 1, 2, 3, 4]}]}, "bitmask"),
    (FREE5, "nope"),
])
def test_solve_errors(client, problem, solver):
    assert client.post("/api/solve", json={"problem": problem, "solver": solver}).status_code == 400


def test_bench(client):
    rows = client.post("/api/bench", json={"problem": FREE5, "solvers": ["bitmask", "dlx"],
                                           "all_solutions": True}).json()
    assert [r["solver"] for r in rows] == ["bitmask", "dlx"]
    assert rows[0]["count"] == rows[1]["count"] > 0
    assert [r["effort_unit"] for r in rows] == ["placements", "placements"]


def test_generate(client):
    gen = client.post("/api/generate", json={"level": 4, "count": 2, "seed": 1}).json()
    assert len(gen) == 2 and all(g["solutions"] == 1 for g in gen)
    assert "name:" in gen[0]["text"]
    assert gen[0]["effort_unit"] == "placements"
    assert client.post("/api/generate", json={"level": 2}).status_code == 422
    assert client.post("/api/generate", json={"level": 5, "width": 5}).status_code == 400


def test_save_card_appends(client, tmp_path):
    gen = client.post("/api/generate", json={"level": 4, "count": 2, "seed": 2}).json()
    for i, g in enumerate(gen):
        r = client.post("/api/cards/save", json={"name": f"Carte {i}", "problem": g["problem"],
                                                 "file": "mes-cartes.txt"})
        assert r.status_code == 200
    files = {f["file"]: f for f in client.get("/api/cards").json()}
    assert [c["name"] for c in files["mes-cartes.txt"]["cards"]] == ["Carte 0", "Carte 1"]


@pytest.mark.parametrize("name", ["../evil.txt", "x.py", ".hidden.txt", "a/b.txt"])
def test_save_card_rejects_bad_file_names(client, name):
    body = {"name": "x", "problem": FREE5, "file": name}
    assert client.post("/api/cards/save", json=body).status_code == 400


def test_format_card(client):
    r = client.post("/api/cards/format", json={"name": "Essai", "problem": FREE5}).json()
    assert r["text"].startswith("name: Essai")
