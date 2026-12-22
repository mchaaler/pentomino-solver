"""Command-line interface: pentomino solve | bench | solvers | cards."""

from __future__ import annotations

import json
import sys

import click

from .cards import Card, load_cards
from .generator import MAX_LEVEL, MIN_LEVEL, GenerationError, format_cards, generate_cards
from .pieces import PIECE_NAMES
from .problem import Problem, render
from .solvers import REGISTRY, get_solver
from .solvers.base import EFFORT_UNITS
from .trace import DEFAULT_MAX_EVENTS, KIND_NAMES, Trace


def _problem_from_options(width, pieces, card, card_name) -> tuple[str, Problem]:
    if card:
        cards = load_cards(card)
        if card_name:
            sel = [c for c in cards if c.name == card_name]
            if not sel:
                raise click.ClickException(
                    f"card {card_name!r} not found ({', '.join(c.name for c in cards)})"
                )
            c: Card = sel[0]
        elif len(cards) == 1:
            c = cards[0]
        else:
            raise click.ClickException(
                "several cards in the file, choose one with --name: "
                + ", ".join(c.name for c in cards)
            )
        return c.name, c.problem
    if width is None:
        raise click.ClickException("give --width or --card")
    allowed = frozenset(pieces.upper()) if pieces else None
    return f"plateau libre 5x{width}", Problem(width, allowed=allowed)


problem_options = [
    click.option("--width", "-w", type=int, help="Largeur du plateau (1..12)."),
    click.option("--pieces", "-p", help="Réserve de pièces, ex. FILNPTUV (défaut : toutes)."),
    click.option("--card", type=click.Path(exists=True, dir_okay=False), help="Fichier de cartes de défi."),
    click.option("--name", "card_name", help="Nom de la carte dans le fichier."),
]


def add_options(opts):
    def deco(f):
        for o in reversed(opts):
            f = o(f)
        return f
    return deco


@click.group()
def main() -> None:
    """Résolution du jeu Katamino avec plusieurs algorithmes."""
    # Windows uses a legacy code page when output is redirected: force UTF-8.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and (stream.encoding or "").lower() != "utf-8":
            stream.reconfigure(encoding="utf-8")


@main.command("solvers")
def list_solvers() -> None:
    """Liste les solveurs et leur disponibilité."""
    for name, cls in REGISTRY.items():
        ok, why = cls.available()
        status = "ok " if ok else "-- "
        extra = "" if ok else f"  [{why}]"
        unit = EFFORT_UNITS[cls.effort_unit]
        click.echo(f"{status}{name:20s} [{cls.kind:7s}] {cls.description} (effort : {unit}){extra}")


@main.command()
@add_options(problem_options)
@click.option("--solver", "-s", default="numba-bitmask-prune", show_default=True)
@click.option("--limit", "-n", type=int, default=1, show_default=True, help="Nombre de solutions (0 = toutes).")
@click.option("--max-nodes", type=int, default=None, help="Plafond d'effort de recherche.")
@click.option("--color/--no-color", default=None)
def solve(width, pieces, card, card_name, solver, limit, max_nodes, color) -> None:
    """Résout un plateau libre ou une carte de défi."""
    title, problem = _problem_from_options(width, pieces, card, card_name)
    s = get_solver(solver)
    color = sys.stdout.isatty() if color is None else color
    res = s.solve(problem, limit=None if limit == 0 else limit, keep=max(limit, 1) if limit else 3,
                  max_nodes=max_nodes)
    click.echo(f"{title} — {solver}: {res.count} solution(s) en {res.seconds * 1000:.1f} ms, "
               f"{res.nodes} {EFFORT_UNITS[s.effort_unit]}{'' if res.exhausted or limit else ' (arrêt anticipé)'}")
    for i, sol in enumerate(res.solutions, 1):
        click.echo(f"\nSolution {i} :")
        click.echo(render(problem, sol, color))
    if not res.solutions:
        click.echo("Aucune solution trouvée" + ("" if res.exhausted else " (recherche interrompue)"))


@main.command()
@add_options(problem_options)
@click.option("--solvers", "-s", "names", default=None,
              help="Liste séparée par des virgules (défaut : tous les disponibles).")
@click.option("--count/--first", default=False,
              help="--count : énumère toutes les solutions ; --first : s'arrête à la première.")
@click.option("--max-nodes", type=int, default=20_000_000, show_default=True)
def bench(width, pieces, card, card_name, names, count, max_nodes) -> None:
    """Compare les solveurs sur un même problème."""
    title, problem = _problem_from_options(width, pieces, card, card_name)
    if names:
        chosen = names.split(",")
    else:
        chosen = [n for n, c in REGISTRY.items() if c.available()[0]]
    for n in chosen:
        if n not in REGISTRY:
            raise click.ClickException(f"unknown solver: {n!r} (available: {', '.join(REGISTRY)})")
    # Efforts are only comparable within one unit: group the solvers by unit.
    units = list(dict.fromkeys(REGISTRY[n].effort_unit for n in chosen))
    chosen.sort(key=lambda n: units.index(REGISTRY[n].effort_unit))
    click.echo(f"{title} — {'toutes les solutions' if count else 'première solution'}"
               f" (plafond d'effort {max_nodes}, dans l'unité de chaque solveur)\n")
    click.echo(f"{'solveur':20s} {'solutions':>10s} {'effort':>12s} {'unité':20s} {'temps (s)':>10s}  complet")
    for n in chosen:
        s = get_solver(n)
        s.warmup()
        r = s.solve(problem, limit=None if count else 1, keep=0, max_nodes=max_nodes)
        full = "oui" if r.exhausted else "non"
        unit = EFFORT_UNITS[s.effort_unit]
        click.echo(f"{n:20s} {r.count:10d} {r.nodes:12d} {unit:20s} {r.seconds:10.3f}  {full}")
    if len(units) > 1:
        click.echo("\nLes efforts ne se comparent qu'entre solveurs de même unité ; les temps, entre tous.")


@main.command("trace")
@add_options(problem_options)
@click.option("--solver", "-s", default="bitmask-prune", show_default=True)
@click.option("--limit", "-n", type=int, default=1, show_default=True, help="Nombre de solutions (0 = toutes).")
@click.option("--max-nodes", type=int, default=None, help="Plafond d'effort de recherche.")
@click.option("--max-events", type=int, default=DEFAULT_MAX_EVENTS, show_default=True,
              help="Plafond du nombre d'événements enregistrés.")
@click.option("--output", "-o", type=click.Path(dir_okay=False, writable=True),
              help="Fichier JSON de sortie (défaut : résumé seulement).")
def trace_cmd(width, pieces, card, card_name, solver, limit, max_nodes, max_events, output) -> None:
    """Enregistre le chemin de résolution d'un solveur (pour la visualisation)."""
    title, problem = _problem_from_options(width, pieces, card, card_name)
    s = get_solver(solver)
    if not s.supports_trace:
        traceable = ", ".join(n for n, c in REGISTRY.items() if c.supports_trace)
        raise click.ClickException(f"solver {solver!r} cannot record a trace (possible: {traceable})")
    tr = Trace(max_events)
    res = s.solve(problem, limit=None if limit == 0 else limit, keep=0, max_nodes=max_nodes, trace=tr)
    counts = ", ".join(f"{name} {tr.count(k)}" for k, name in enumerate(KIND_NAMES))
    click.echo(f"{title} — {solver}: {res.count} solution(s), {res.nodes} {EFFORT_UNITS[s.effort_unit]}, "
               f"{len(tr)} événements ({counts}){' — TRONQUÉ' if tr.truncated else ''}")
    if output:
        with open(output, "w", encoding="utf-8", newline="\n") as f:
            json.dump(tr.to_dict(problem, solver, res), f, separators=(",", ":"))
        click.echo(f"trace écrite dans {output}")


@main.command()
@click.option("--level", "-l", type=click.IntRange(MIN_LEVEL, MAX_LEVEL), required=True,
              help=f"Niveau = nombre de pièces à placer ({MIN_LEVEL} à {MAX_LEVEL}).")
@click.option("--width", "-w", type=int, default=None,
              help="Largeur du plateau (défaut : tirée entre niveau + 1 et 12).")
@click.option("--count", "-c", type=int, default=1, show_default=True, help="Nombre de cartes.")
@click.option("--seed", type=int, default=None, help="Graine (même graine = mêmes cartes).")
@click.option("--free-pool", is_flag=True, help="Réserve libre : toutes les pièces non pré-posées.")
@click.option("--allow-multiple", is_flag=True, help="Accepter les cartes à plusieurs solutions.")
@click.option("--max-attempts", type=int, default=200, show_default=True, help="Essais par carte.")
@click.option("--output", "-o", type=click.Path(dir_okay=False, writable=True),
              help="Fichier de cartes à écrire (défaut : affichage).")
@click.option("--append", is_flag=True, help="Ajouter les cartes à la fin du fichier de sortie.")
def generate(level, width, count, seed, free_pool, allow_multiple, max_attempts, output, append) -> None:
    """Génère des cartes de défi d'un niveau donné."""
    try:
        gen = generate_cards(level, count, width, seed=seed, free_pool=free_pool,
                             allow_multiple=allow_multiple, max_attempts=max_attempts)
    except (ValueError, GenerationError) as e:
        raise click.ClickException(str(e)) from e
    text = format_cards([g.card for g in gen], [g.comments() for g in gen])
    if output:
        mode = "a" if append else "w"
        with open(output, mode, encoding="utf-8", newline="\n") as f:
            if append and f.tell() > 0:
                f.write("---\n")
            f.write(text)
        click.echo(f"{len(gen)} carte(s) écrite(s) dans {output}")
    else:
        click.echo(text, nl=False)


@main.command()
@click.option("--host", default="127.0.0.1", show_default=True, help="Adresse d'écoute.")
@click.option("--port", default=8000, show_default=True, help="Port HTTP.")
@click.option("--cards-dir", default="cards", show_default=True, type=click.Path(file_okay=False),
              help="Dossier des fichiers de cartes (lecture et enregistrement).")
@click.option("--browser/--no-browser", default=True, help="Ouvrir le navigateur au démarrage.")
def ui(host, port, cards_dir, browser) -> None:
    """Lance l'interface web locale."""
    import threading
    import webbrowser

    import uvicorn

    from .web import create_app

    url = f"http://{host}:{port}/"
    click.echo(f"Interface Pentomino Solver sur {url} (Ctrl+C pour arrêter)")
    if browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    uvicorn.run(create_app(cards_dir), host=host, port=port, log_level="warning")


@main.command()
@click.argument("file", type=click.Path(exists=True, dir_okay=False))
@click.option("--solver", "-s", default="numba-bitmask-prune", show_default=True)
def cards(file, solver) -> None:
    """Résout toutes les cartes d'un fichier et affiche le nombre de solutions."""
    s = get_solver(solver)
    for c in load_cards(file):
        r = s.solve(c.problem, limit=None, keep=0)
        click.echo(f"{c.name:20s} largeur {c.problem.width:2d}, {len(c.problem.fixed)} pré-posée(s), "
                   f"{c.problem.to_place} à placer → {r.count} solution(s) ({r.seconds * 1000:.1f} ms)")


if __name__ == "__main__":
    main()
