# Pentomino Solver — contexte pour les sessions suivantes

Résolution du jeu Katamino (Python, uv) avec plusieurs solveurs comparables : Python pur, Numba, Rust (PyO3),
clingo, CP-SAT. Règles du jeu et modèle : `docs/modelisation.md` ; carte des modules : `README.md` ;
détail de chaque solveur : `docs/algorithmes/` ; interface `Solver` : `docs/ajouter-un-solveur.md`.

## Règles à respecter
- **Indexation des cases en colonne d'abord : bit = c*5 + r.** Masques, offsets et élagage en dépendent.
- `compiled.py` est le format d'échange avec Numba et Rust : si on le change, mettre à jour les `nb_*.py`, les `rs_*.py`
  et `rust/src/` ensemble.
- Les noyaux Numba et Rust de `bitmask`, `bitmask-mrv` et `dlx` sont volontairement identiques ligne à ligne : garder
  cette parité. `numba-memo` et `rust-memo` ont des codes différents, mais les mêmes compteurs que `memo` (testé).
- Tous les solveurs donnent le même `count` (tests différentiels) ; 5x12 avec les 12 pièces = **4040** solutions.
- On ne compare que des efforts de même unité (`Solver.effort_unit`). `max_nodes` n'est jamais dépassé, sauf par `cpsat`
  (plafond approché).
- Pas de trace pour les solveurs Numba, Rust et `memo` : c'est un choix, pas un manque.
- `cpsat` : garder `num_workers = 1` et `keep_all_feasible_solutions_in_presolve`, sinon le décompte est faux alors que
  le statut reste `OPTIMAL`.
- `solvers/pentomino.lp` est recopié tel quel dans `docs/algorithmes/asp.md` (un test compare les deux).
- Tests : `httpx2` et non `httpx`, que Starlette déclare déprécié pour son `TestClient`.

## Dépôt public
- Projet non officiel : « Katamino » ne sert qu'à désigner le jeu (marque de son propriétaire), jamais à nommer le projet.
- Ne jamais commiter les cartes officielles, ni la règle, le logo ou des photos du jeu : les cartes se saisissent dans
  `cards/officielles*.txt`, ignoré par git. Celles de `cards/exemples.txt` sont inventées.

## Commandes
    uv sync --group rust --group asp --group cpsat   # tous les solveurs ; un groupe non nommé est retiré
    uv run pytest ; uv run pytest -m slow            # -m slow : 5x12 complet, environ 2 min
    uv run pentomino bench -w 7 --count
    uv run pentomino ui
    uvx zensical serve                               # aperçu de la doc
    uv run python docs/scripts/bench.py              # mesures → docs/data/bench.json (-w 6 7 : ces plateaux seulement)
    uv run python docs/scripts/figures.py            # figures SVG de la doc

## Documentation
- `docs/` (Zensical, pas MkDocs), en français ; publiée à chaque push sur `main`.
- Les temps des solveurs sont seulement dans `docs/algorithmes/performances.md` ; les pages des solveurs y renvoient et ne
  gardent que les mesures propres à leur sujet.
- Captures dans `docs/assets/ui/`, viewport 1532×927 à l'échelle 100 %, par le navigateur de PyCharm ou, si son panneau est
  trop étroit (image réduite, clics sans effet), par Edge headless piloté en CDP depuis Node :
  - `trace.png`, `compare.png` : onglet Générer, niveau 8, 3 cartes, graine 7, 1re carte, `bitmask-prune` avec trace,
    événement 3 (élagage) ;
  - `editor.png` : onglet Éditeur sur cette carte, pièce T en aperçu au survol.

## Pistes pour la suite
- Saisir les vraies cartes de défi (60 cartes) dans `cards/officielles*.txt`.
- Solveur SAT pur (pysat), pour comparer un autre paradigme.
- Rust : parallélisme (rayon) en répartissant les premiers niveaux de l'arbre ; libérer le GIL.
- Élagage plus fin (régions trop petites pour les pièces restantes, symétrie du plateau pour diviser le décompte).
