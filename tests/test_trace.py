import json

import pytest

from pentomino_solver import Problem, Trace, get_solver, load_cards
from pentomino_solver.compiled import compile_problem
from pentomino_solver.solvers import REGISTRY
from pentomino_solver.trace import PLACE, PRUNE, REMOVE, SOLUTION

from test_pentomino import CARDS

TRACEABLE = [n for n, c in REGISTRY.items() if c.supports_trace and c.available()[0]]
NOT_TRACEABLE = [n for n, c in REGISTRY.items() if not c.supports_trace and c.available()[0]]


def problems():
    return [Problem(4), Problem(3, allowed=frozenset("ILPUV")), load_cards(CARDS)[0].problem]


def test_python_solvers_are_traceable():
    assert {"naive", "bitmask", "bitmask-prune", "dlx", "bitmask-mrv"} <= set(TRACEABLE)


def mrv_vs_dlx_problems():
    return [(f"5x{w}", Problem(w)) for w in (3, 4, 5)] + [
        (card.name, card.problem) for card in load_cards(CARDS)
    ]


@pytest.mark.parametrize("label,pb", mrv_vs_dlx_problems(), ids=lambda v: v if isinstance(v, str) else "")
def test_bitmask_mrv_walks_the_same_tree_as_dlx(label, pb):
    # same heuristic (most constrained cell, ties to the smallest cell, candidates in table
    # order): the two solvers make exactly the same moves, only the cost per node differs
    traces = {}
    for name in ("bitmask-mrv", "dlx"):
        tr = Trace(max_events=None)
        r = get_solver(name).solve(pb, limit=None, keep=0, trace=tr)
        traces[name] = (r.count, r.nodes, list(tr.events()))
    assert traces["bitmask-mrv"] == traces["dlx"]


@pytest.mark.parametrize("name", TRACEABLE)
@pytest.mark.parametrize("pb_index", range(3))
def test_trace_replays_to_the_returned_solutions(name, pb_index):
    pb = problems()[pb_index]
    tr = Trace()
    r = get_solver(name).solve(pb, limit=None, keep=10_000, trace=tr)
    assert not tr.truncated
    assert tr.count(PLACE) == r.nodes
    assert tr.count(REMOVE) == r.nodes  # every move is taken back
    assert tr.count(SOLUTION) == r.count
    cp = compile_problem(pb)
    replayed = {cp.to_solution(s) for s in tr.solutions()}  # also checks stack discipline
    assert replayed == set(r.solutions)


@pytest.mark.parametrize("name", TRACEABLE)
def test_trace_does_not_change_the_result(name):
    s = get_solver(name)
    plain = s.solve(Problem(5), limit=3, keep=3)
    traced = s.solve(Problem(5), limit=3, keep=3, trace=Trace())
    assert (plain.count, plain.nodes, plain.solutions) == (traced.count, traced.nodes, traced.solutions)


def test_prune_events_point_to_empty_cells():
    pb = Problem(5)
    cp = compile_problem(pb)
    tr = Trace()
    get_solver("bitmask-prune").solve(pb, limit=None, trace=tr)
    assert tr.count(PRUNE) > 0
    occ = cp.init_occ
    for kind, value in tr.events():
        if kind == PLACE:
            occ |= cp.placements[value].mask
        elif kind == REMOVE:
            occ &= ~cp.placements[value].mask
        elif kind == PRUNE:
            assert not occ >> value & 1


def test_unpruned_bitmask_has_no_prune_events():
    tr = Trace()
    get_solver("bitmask").solve(Problem(4), limit=None, trace=tr)
    assert tr.count(PRUNE) == 0


def test_truncated_trace_keeps_result_exact():
    tr = Trace(max_events=100)
    r = get_solver("bitmask").solve(Problem(5), limit=None, trace=tr)
    assert tr.truncated and len(tr) == 100
    assert r.count == get_solver("bitmask").solve(Problem(5), limit=None).count


@pytest.mark.parametrize("name", NOT_TRACEABLE)
def test_untraceable_solvers_refuse_a_trace(name):
    with pytest.raises(ValueError):
        get_solver(name).solve(Problem(3), trace=Trace())


def test_to_dict_is_json_and_self_contained():
    pb = load_cards(CARDS)[0].problem
    tr = Trace()
    r = get_solver("dlx").solve(pb, limit=1, trace=tr)
    data = json.loads(json.dumps(tr.to_dict(pb, "dlx", r)))
    assert data["problem"]["width"] == pb.width
    assert len(data["placements"]) == len(compile_problem(pb).placements)
    assert data["result"]["count"] == 1
    assert len(data["events"]) == len(tr)
