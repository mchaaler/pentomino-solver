# API HTTP

Le serveur de `pentomino ui` expose une API JSON sous `/api/`. La documentation interactive (OpenAPI)
est disponible sur `http://127.0.0.1:8000/api/docs` quand le serveur tourne.

Un **problème** s'écrit :

```json
{
  "width": 6,
  "fixed": [{"piece": "X", "cells": [6, 10, 11, 12, 16]}],
  "allowed": ["I", "L", "N", "P", "T", "U", "V", "Y"]
}
```

| Méthode et chemin | Corps | Réponse |
|---|---|---|
| `GET /api/meta` | — | pièces et orientations, solveurs (disponibilité, trace, unité d'effort), unités d'effort et leurs libellés (`effort_units`), niveaux, valeurs par défaut |
| `GET /api/cards` | — | fichiers de `--cards-dir` et leurs cartes |
| `POST /api/solve` | `problem`, `solver`, `limit` (0 = toutes), `max_nodes`, `trace`, `max_events` | `result`, `solutions` (200 au plus), `trace` ([format](trace.md)) ou `null` |
| `POST /api/bench` | `problem`, `solvers` (facultatif), `all_solutions`, `max_nodes` | une ligne par solveur : solutions, effort (`nodes`) et son unité (`effort_unit`), temps, complet |
| `POST /api/generate` | `level`, `width`, `count` (≤ 20), `seed`, `free_pool`, `allow_multiple` | cartes : nom, graine, problème, texte, effort (toujours en placements) |
| `POST /api/cards/format` | `name`, `problem` | `text` : la carte au [format texte](cartes.md) |
| `POST /api/cards/save` | `name`, `problem`, `file` | ajoute la carte à `file` dans `--cards-dir` (nom de fichier simple en `.txt`) |

## Paramètres et valeurs par défaut

Un paramètre absent prend la valeur par défaut indiquée ; « obligatoire » signifie qu'il n'en a pas.

| Route | Paramètre | Défaut | Contraintes et remarques |
|---|---|---|---|
| `/api/solve` | `problem`, `solver` | obligatoires | |
| | `limit` | `1` | `0` = toutes les solutions |
| | `max_nodes` | aucun plafond | ≥ 1 ; l'interface propose 2 000 000 pour les solveurs Python |
| | `trace` | `true` | ignoré (`trace: null`) si le solveur ne sait pas tracer |
| | `max_events` | `1000000` | de 1 à 5 000 000 |
| `/api/bench` | `problem` | obligatoire | |
| | `solvers` | tous les disponibles | liste de noms |
| | `all_solutions` | `false` | `false` = première solution seulement |
| | `max_nodes` | `2000000` | ≥ 1, `null` = aucun plafond |
| `/api/generate` | `level` | obligatoire | de 3 à 10 |
| | `width` | au hasard | entre `level + 1` et 12 si absente |
| | `count` | `1` | de 1 à 20 |
| | `seed` | au hasard | |
| | `free_pool`, `allow_multiple` | `false` | |
| `/api/cards/format`, `/api/cards/save` | `name`, `problem` | obligatoires | `name` : 1 à 80 caractères |
| `/api/cards/save` | `file` | obligatoire | lettres, chiffres, `-`, `_`, `.` et espaces, terminé par `.txt` |

Dans la réponse de `/api/solve`, `result` contient `count`, `nodes`, `effort_unit` (unité de `nodes`, voir
[Mesurer l'effort](../algorithmes/index.md#mesurer-leffort)), `seconds`, `exhausted` et `kept`
(nombre de solutions renvoyées dans `solutions`, 200 au plus).

## Erreurs

- Un problème invalide (pièce qui ne forme pas sa lettre, chevauchement, réserve trop petite…), un solveur
  inconnu, un nom de fichier refusé ou une génération impossible donnent une erreur **400** avec un message dans
  `detail`.
- Un paramètre du mauvais type ou hors limites (par exemple `count: 50`) donne une erreur **422**, avec
  le détail du champ en cause.

```bash
curl -s -X POST http://127.0.0.1:8000/api/solve -H "Content-Type: application/json" \
  -d '{"problem": {"width": 5}, "solver": "rust-bitmask-prune", "limit": 0}'
```
