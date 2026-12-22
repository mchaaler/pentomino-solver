# Pentomino Solver — solveurs interchangeables et visualisation

Résolution du jeu Katamino (plateau 5 × 1 à 5 × 12, 12 pentominos, cartes de défi) avec dix-huit solveurs
comparables — Python pur (naïf, masques de bits, case la plus contrainte, Dancing Links, mémoïsation), Numba, Rust,
Answer Set Programming (clingo) et programmation par contraintes (OR-Tools CP-SAT) — une interface web
qui rejoue pas à pas le chemin de résolution, et un générateur de cartes par niveau.

![Une solution du 5×12](docs/assets/figures/solution-5x12.svg)

## Démarrage rapide

    uv sync                   # dépendances Python
    uv sync --group rust      # optionnel : la même chose, plus le backend Rust
    uv sync --group rust --group asp --group cpsat   # optionnel : Rust, clingo (asp) et OR-Tools (cpsat)
    uv run pentomino ui       # interface web sur http://127.0.0.1:8000

Rust, clingo et OR-Tools sont des groupes de dépendances optionnels : sans eux, les solveurs correspondants sont
simplement marqués indisponibles. `uv sync` installe **exactement** les groupes nommés et retire les autres :
nommez à chaque fois tous ceux que vous utilisez. `uv run`, lui, ne retire rien.

Détails (chaîne Rust, reconstruction, Windows, WSL) dans `docs/installation.md`.

## Ligne de commande

    uv run pentomino solvers                          # solveurs et disponibilité
    uv run pentomino solve -w 8 -s numba-bitmask-prune -n 3   # 3 solutions, plateau libre 5x8
    uv run pentomino solve --card cards/exemples.txt --name "Exemple 2" -n 0  # toutes
    uv run pentomino cards cards/exemples.txt         # nombre de solutions par carte
    uv run pentomino bench -w 7 --count               # compare tous les solveurs
    uv run pentomino trace -w 6 -s dlx -o trace.json  # chemin de résolution (JSON)
    uv run pentomino generate -l 7 -c 3 --seed 42     # 3 cartes de niveau 7 (7 pièces à placer)
    uv run pentomino ui                               # interface web locale
    uv run pytest                                     # tests (-m slow : 5x12 complet)

## Documentation

**Documentation en ligne : <https://mchaaler.github.io/pentomino-solver/>**

La documentation (installation Windows/Linux, utilisation, modélisation, algorithmes illustrés,
performances, générateur, ajout d'un solveur, formats) est dans `docs/`, construite avec Zensical :

    uvx zensical serve            # aperçu local
    uvx zensical build --clean    # site statique dans site/

Elle est republiée sur GitHub Pages par `.github/workflows/docs.yml` à chaque push sur `main`.

## Architecture

- `pieces.py`, `problem.py` : pentominos, orientations, `Problem`, `Placement`. Cases indexées colonne d'abord (bit = c*5 + r).
- `compiled.py` : placements précalculés (masques u64, index CSR par plus petite case), format d'échange avec Numba et Rust.
- `solvers/` : un solveur = une classe `Solver` enregistrée avec `@register` (voir `docs/ajouter-un-solveur.md`).
- `trace.py` : enregistrement du chemin de résolution ; `generator.py` : cartes par niveau ; `cards.py` : format texte.
- `web/` : interface (FastAPI + HTML/JS sans dépendance externe) ; `rust/` : extension PyO3 `pentomino_rs`.
- `solvers/pentomino.lp` : le programme logique du solveur `asp` (clingo), livré avec le paquet.

## Crédits

Développé avec l'aide de Claude (Anthropic), via Claude Code. Les cartes de `cards/exemples.txt` sont
inventées : ce ne sont pas les cartes officielles du jeu.

## Mentions

Projet personnel non officiel, sans lien avec Gigamic, l'éditeur du jeu Katamino. « Katamino » est une marque de son
propriétaire, citée ici seulement pour désigner le jeu.

Code sous licence MIT (voir `LICENSE`).
