import pytest

from pentomino_solver import Problem, Trace, get_solver, load_cards, parse_card
from pentomino_solver.solvers import REGISTRY, cpsat

from test_pentomino import CARDS, check_solution

pytestmark = pytest.mark.skipif(not REGISTRY["cpsat"].available()[0], reason="OR-Tools not installed")


def test_cpsat_finds_the_same_solutions_as_bitmask():
    pb = Problem(5)
    r = get_solver("cpsat").solve(pb, limit=None, keep=10_000)
    ref = get_solver("bitmask").solve(pb, limit=None, keep=10_000)
    assert (r.count, r.exhausted) == (856, True)
    assert {frozenset(s) for s in r.solutions} == {frozenset(s) for s in ref.solutions}


def test_cpsat_counts_branches_without_trace():
    cls = REGISTRY["cpsat"]
    assert (cls.effort_unit, cls.supports_trace) == ("branches", False)
    with pytest.raises(ValueError):
        get_solver("cpsat").solve(Problem(3), trace=Trace())


def test_cpsat_is_unavailable_without_ortools(monkeypatch):
    monkeypatch.setattr(cpsat, "HAVE_ORTOOLS", False)
    ok, why = REGISTRY["cpsat"].available()
    assert not ok and "uv sync --group cpsat" in why


@pytest.mark.parametrize("limit", [1, 2, 10, 500])
def test_cpsat_respects_the_limit(limit):
    r = get_solver("cpsat").solve(Problem(6), limit=limit, keep=0)
    assert (r.count, r.solutions, r.exhausted) == (limit, [], False)


def test_cpsat_limit_above_the_count_changes_nothing():
    r = get_solver("cpsat").solve(Problem(6), limit=10_000, keep=0)
    assert (r.count, r.exhausted) == (2164, True)


def test_cpsat_keeps_valid_distinct_solutions():
    pb = Problem(6)
    r = get_solver("cpsat").solve(pb, limit=None, keep=50)
    assert r.count == 2164 and len(r.solutions) == 50
    assert len({frozenset(s) for s in r.solutions}) == 50
    for sol in r.solutions:
        check_solution(pb, sol)


def test_cpsat_keeps_the_pre_placed_pieces_of_a_card():
    card = load_cards(CARDS)[0]
    r = get_solver("cpsat").solve(card.problem, limit=None, keep=5)
    assert r.solutions
    for sol in r.solutions:
        check_solution(card.problem, sol)


def test_cpsat_effort_cap_stops_the_search_early():
    # the cap is approximate (CP-SAT cannot limit its branches), but the search does stop
    solver = get_solver("cpsat")
    r = solver.solve(Problem(8), limit=None, keep=0, max_nodes=1000)
    assert not r.exhausted and r.count < 13632 and r.nodes < 100_000  # 325 000 branches without cap
    r = solver.solve(Problem(8), limit=None, keep=0, max_nodes=0)
    assert (r.count, r.nodes, r.exhausted) == (0, 0, False)


def test_cpsat_effort_cap_applies_without_any_solution():
    # no solution ever reaches the callback: the conflict limit has to stop the search
    pb = Problem(8, allowed=frozenset("FILTVWXZ"))
    solver = get_solver("cpsat")
    r = solver.solve(pb, limit=None)
    assert (r.count, r.exhausted) == (0, True)
    r = solver.solve(pb, limit=None, max_nodes=100)
    assert (r.count, r.exhausted) == (0, False)


def test_cpsat_effort_cap_above_the_effort_changes_nothing():
    solver = get_solver("cpsat")
    free = solver.solve(Problem(5), limit=None, keep=0)
    capped = solver.solve(Problem(5), limit=None, keep=0, max_nodes=free.nodes + 1)
    assert (capped.count, capped.nodes, capped.exhausted) == (free.count, free.nodes, True)


def test_cpsat_reports_its_statistics():
    r = get_solver("cpsat").solve(Problem(4), limit=None, keep=0)
    assert r.nodes > 0
    assert {"conflicts", "restarts", "propagations", "build_seconds", "solver_seconds"} <= set(r.extra)


def test_cpsat_proves_that_a_card_has_no_solution():
    # the corner cell is isolated: no placement covers it
    card = parse_card("name: x\n. X . . .\nX X X . .\n. X . . .\n. . . . .\n. . . . .")
    r = get_solver("cpsat").solve(card.problem, limit=None)
    assert (r.count, r.exhausted) == (0, True)


def test_cpsat_solves_a_board_already_full():
    # nothing to place: the empty set of placements is the one solution
    pb = Problem(1, fixed=get_solver("bitmask").solve(Problem(1), limit=1, keep=1).solutions[0])
    r = get_solver("cpsat").solve(pb, limit=None, keep=1)
    assert (r.count, r.exhausted) == (1, True)
    assert r.solutions == [pb.fixed]


@pytest.mark.slow
def test_cpsat_full_rectangle_5x12():
    r = get_solver("cpsat").solve(Problem(12), limit=None, keep=0)
    assert (r.count, r.exhausted) == (4040, True)
