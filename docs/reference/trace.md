# Format de la trace

Produite par `pentomino trace -o trace.json`, par l'API `/api/solve` (champ `trace`) ou en Python
par `Trace.to_dict(problem, solver, result)`. Le fichier se suffit à lui-même : il contient le problème et la table des
placements, ce qui permet de rejouer la recherche sans le code Python.

```json
{
  "version": 1,
  "solver": "bitmask-prune",
  "problem": {"width": 5, "fixed": [], "allowed": null},
  "placements": [
    {"piece": "F", "cells": [0, 1, 6, 7, 11]},
    {"piece": "F", "cells": [0, 5, 6, 7, 11]},
    "…"
  ],
  "kinds": ["place", "remove", "prune", "solution"],
  "events": [[0, 0], [0, 101], [0, 183], [0, 207], [2, 12], [1, 207],
             [0, 222], [2, 12], [1, 222], "…"],
  "truncated": false,
  "result": {"count": 1, "nodes": 7, "exhausted": false, "seconds": 0.0001}
}
```

Cet extrait est le début de la trace réelle de `pentomino trace -w 5 -o trace.json` (`bitmask-prune`,
première solution) : 571 placements, 17 événements. On y lit quatre poses (placements 0, 101, 183
et 207), un élagage sur la case 12, le retrait du placement 207, puis un nouvel essai (222) aussitôt
élagué et retiré.

| Champ | Contenu |
|---|---|
| `problem` | largeur, pièces pré-posées (`piece`, `cells`), réserve (`null` = libre) |
| `placements` | tous les placements du problème, dans l'ordre de `compile_problem` ; les événements y renvoient par index |
| `events` | paires `[type, valeur]` dans l'ordre chronologique |
| `truncated` | `true` si le plafond d'événements a été atteint (la suite n'est pas enregistrée) |
| `result` | le résultat du solveur (présent si la trace accompagne un résultat) |

Les cases sont numérotées `bit = colonne × 5 + ligne` (voir [Modélisation](../modelisation.md#numerotation-des-cases)).

## Types d'événements

| Code | Nom | Valeur | Sens |
|---|---|---|---|
| 0 | `place` | index de placement | on pose ce placement (un nœud) |
| 1 | `remove` | index de placement | on le retire ; c'est toujours le dernier posé |
| 2 | `prune` | case (bit) | la branche est abandonnée : la case est dans une région vide impossible (bitmask-prune) ou ne peut plus être couverte (dlx, bitmask-mrv) |
| 3 | `solution` | `-1` | les placements posés (plus les pièces pré-posées) forment une solution |

## Rejouer une trace

L'état à un instant donné est la **pile** des placements posés :

```python
stack = []
for kind, value in data["events"]:
    if kind == 0:
        stack.append(value)
    elif kind == 1:
        stack.pop()
    elif kind == 3:
        solution = [data["placements"][i] for i in stack]
```

L'interface web garde un instantané de la pile tous les 2 048 événements : aller à n'importe quel moment
coûte au plus 2 048 pas de rejeu.

## Garanties (testées)

- nombre d'événements `place` = nombre de `remove` = `nodes` du résultat (trace non tronquée) ;
- nombre d'événements `solution` = nombre de solutions ;
- rejouer la trace redonne exactement les solutions du résultat ;
- une case signalée par `prune` est vide à ce moment-là.
