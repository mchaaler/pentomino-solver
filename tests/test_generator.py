import pytest

from pentomino_solver import get_solver, parse_card, parse_cards
from pentomino_solver.generator import (
    GenerationError, format_card, format_cards, generate_card, generate_cards, random_tiling,
)
from pentomino_solver.solvers import REGISTRY

import random

from click.testing import CliRunner

from pentomino_solver.cli import main


def check_tiling(width, tiling):
    cells = [b for p in tiling for b in p.cells]
    assert len(cells) == len(set(cells)) == 5 * width
    assert len({p.piece for p in tiling}) == width


@pytest.mark.parametrize("width", [3, 5, 8, 12])
def test_random_tiling_is_a_tiling(width):
    check_tiling(width, random_tiling(width, random.Random(width)))


def test_random_tiling_varies_with_the_rng():
    tilings = {random_tiling(8, random.Random(s)) for s in range(5)}
    assert len(tilings) > 1


@pytest.mark.parametrize("level", [3, 5, 7])
def test_generated_card_has_a_unique_solution(level):
    (g,) = generate_cards(level, seed=level)
    pb = g.problem
    assert pb.to_place == level
    assert len(pb.fixed) >= 1
    assert pb.allowed is not None and len(pb.allowed) == level  # exact pool
    assert g.solutions == 1
    # checked with an independent solver
    assert get_solver("dlx").solve(pb, limit=None).count == 1


def test_generation_is_reproducible_and_independent_of_the_solver():
    a = generate_cards(5, count=3, seed=123)
    b = generate_cards(5, count=3, seed=123, solver=get_solver("bitmask-prune"))
    assert [g.problem for g in a] == [g.problem for g in b]
    assert [g.nodes for g in a] == [g.nodes for g in b]  # prune solvers explore the same tree
    assert len({g.problem for g in a}) == 3


def test_card_effort_is_measured_in_placements():
    from pentomino_solver.solvers.py_bitmask import BitmaskPruneSolver

    class BranchCounter(BitmaskPruneSolver):  # same search, effort declared in another unit
        effort_unit = "branches"

    with pytest.raises(ValueError, match="placements"):
        generate_cards(4, seed=1, solver=BranchCounter())


def test_card_seed_reproduces_a_single_card():
    cards = generate_cards(4, count=2, seed=7)
    again = generate_cards(4, count=1, seed=cards[1].seed)
    assert again[0].problem == cards[1].problem


def test_width_and_free_pool():
    (g,) = generate_cards(4, width=9, seed=1, free_pool=True)
    assert g.problem.width == 9 and g.problem.allowed is None
    assert len(g.problem.fixed) == 5
    assert get_solver("bitmask-prune").solve(g.problem, limit=None).count == 1


def test_allow_multiple_accepts_several_solutions():
    (g,) = generate_cards(4, width=4, seed=3, allow_multiple=True)
    assert g.solutions >= 1 and not g.problem.fixed


@pytest.mark.parametrize("kwargs", [
    dict(level=2), dict(level=11), dict(level=5, width=4), dict(level=5, width=13), dict(level=5, width=5),
])
def test_invalid_arguments(kwargs):
    with pytest.raises(ValueError):
        generate_cards(**kwargs, seed=0)


def test_generation_error_when_attempts_run_out():
    # 10 pieces to place on a 5x11 board: unique cards are rare, one attempt is not enough here
    with pytest.raises(GenerationError):
        generate_card(10, 11, seed=0, max_attempts=1)


def test_format_card_round_trip():
    gen = generate_cards(6, count=2, seed=99)
    text = format_cards([g.card for g in gen], [g.comments() for g in gen])
    back = parse_cards(text)
    assert [c.problem for c in back] == [g.problem for g in gen]
    assert [c.name for c in back] == [g.card.name for g in gen]
    single = parse_card(format_card(gen[0].card))
    assert single.problem == gen[0].problem


def test_cli_generate_writes_cards(tmp_path):
    out = tmp_path / "gen.txt"
    runner = CliRunner()
    r1 = runner.invoke(main, ["generate", "-l", "5", "-c", "2", "--seed", "5", "-o", str(out)])
    r2 = runner.invoke(main, ["generate", "-l", "4", "--seed", "6", "-o", str(out), "--append"])
    assert r1.exit_code == 0 and r2.exit_code == 0, (r1.output, r2.output)
    cards = parse_cards(out.read_text(encoding="utf-8"))
    assert [c.problem.to_place for c in cards] == [5, 5, 4]


def test_cli_generate_reports_invalid_width():
    r = CliRunner().invoke(main, ["generate", "-l", "5", "-w", "5"])
    assert r.exit_code != 0 and "unique solution" in r.output
