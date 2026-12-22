import pytest

from pentomino_solver import Problem, Trace, get_solver, load_cards
from pentomino_solver.solvers import REGISTRY, asp

from test_pentomino import CARDS, check_solution

pytestmark = pytest.mark.skipif(not REGISTRY["asp"].available()[0], reason="clingo not installed")


def test_asp_counts_choices_without_trace():
    cls = REGISTRY["asp"]
    assert (cls.effort_unit, cls.supports_trace) == ("choices", False)
    with pytest.raises(ValueError):
        get_solver("asp").solve(Problem(3), trace=Trace())


def test_asp_is_unavailable_without_clingo(monkeypatch):
    monkeypatch.setattr(asp, "HAVE_CLINGO", False)
    ok, why = REGISTRY["asp"].available()
    assert not ok and "uv sync --group asp" in why


def test_asp_program_ships_with_the_package():
    text = asp.program()
    assert "#show place/1." in text and ":- cell(C)" in text


def test_asp_documentation_shows_the_program_as_shipped():
    from pathlib import Path

    page = Path(__file__).parent.parent / "docs" / "algorithmes" / "asp.md"
    assert asp.program() in page.read_text(encoding="utf-8")


def test_asp_finds_the_same_solutions_as_bitmask():
    pb = Problem(5)
    r = get_solver("asp").solve(pb, limit=None, keep=10_000)
    ref = get_solver("bitmask").solve(pb, limit=None, keep=10_000)
    assert (r.count, r.exhausted) == (856, True)
    assert {frozenset(s) for s in r.solutions} == {frozenset(s) for s in ref.solutions}


def test_asp_respects_the_limit():
    solver = get_solver("asp")
    r = solver.solve(Problem(6), limit=10, keep=0)
    assert (r.count, r.exhausted) == (10, False)
    r = solver.solve(Problem(6), limit=10_000, keep=0)
    assert (r.count, r.exhausted) == (2164, True)


def test_asp_keeps_valid_distinct_solutions():
    pb = Problem(6)
    r = get_solver("asp").solve(pb, limit=None, keep=50)
    assert r.count == 2164 and len(r.solutions) == 50
    assert len({frozenset(s) for s in r.solutions}) == 50
    for sol in r.solutions:
        check_solution(pb, sol)


def test_asp_keeps_the_pre_placed_pieces_of_a_card():
    card = load_cards(CARDS)[0]
    r = get_solver("asp").solve(card.problem, limit=None, keep=5)
    assert r.solutions
    for sol in r.solutions:
        check_solution(card.problem, sol)


def test_asp_effort_cap_stops_at_the_cap():
    solver = get_solver("asp")
    r = solver.solve(Problem(8), limit=None, keep=0, max_nodes=1000)
    assert (r.nodes, r.exhausted) == (1000, False)
    assert r.count < 13632
    r = solver.solve(Problem(8), limit=None, keep=0, max_nodes=0)
    assert (r.count, r.nodes, r.exhausted) == (0, 0, False)


def test_asp_effort_cap_above_the_effort_changes_nothing():
    solver = get_solver("asp")
    free = solver.solve(Problem(5), limit=None, keep=0)
    capped = solver.solve(Problem(5), limit=None, keep=0, max_nodes=free.nodes + 1)
    assert (capped.count, capped.nodes, capped.exhausted) == (free.count, free.nodes, True)


def test_asp_reports_clingo_statistics():
    r = get_solver("asp").solve(Problem(4), limit=None, keep=0)
    assert r.nodes > 0
    assert {"conflicts", "restarts", "atoms", "rules", "ground_seconds"} <= set(r.extra)


def test_asp_solves_a_board_already_full():
    # nothing to place: the empty set of placements is the one solution
    pb = Problem(1, fixed=get_solver("bitmask").solve(Problem(1), limit=1, keep=1).solutions[0])
    r = get_solver("asp").solve(pb, limit=None, keep=1)
    assert (r.count, r.exhausted) == (1, True)
    assert r.solutions == [pb.fixed]


@pytest.mark.slow
def test_asp_full_rectangle_5x12():
    r = get_solver("asp").solve(Problem(12), limit=None, keep=0)
    assert (r.count, r.exhausted) == (4040, True)
