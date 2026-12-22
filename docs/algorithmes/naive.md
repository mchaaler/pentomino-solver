# Backtracking naïf (`naive`)

## L'idée

`naive` cherche comme un joueur méthodique : il prend la première case vide, y essaie chaque pièce dans chaque
orientation, et revient en arrière quand plus rien ne tient. C'est le solveur le plus simple possible, **sans
précalcul ni élagage** : il sert de référence aux autres.

Remplir toujours la première case vide garantit que chaque solution est trouvée **une seule fois** : dans une
solution, cette case est couverte par exactement une pièce. Sans cette règle, le même pavage serait retrouvé dans
tous les ordres de pose possibles.

## L'algorithme

- le plateau est une grille de booléens (`list[list[bool]]`) ;
- à chaque étape, on cherche la première case vide en parcourant les colonnes de gauche à droite ;
- on essaie chaque pièce de la réserve non encore utilisée, dans chacune de ses orientations, **ancrée**
  sur cette case : l'orientation est décalée pour que sa première case (dans l'ordre colonne d'abord)
  tombe sur la case vide ;
- si toutes les cases de la pièce sont dans le plateau et libres, on la pose et on continue.

```text
chercher(grid, used, remaining):
    si remaining == 0 : solution trouvée
    (r0, c0) ← première case vide de grid
    pour chaque pièce name de pool qui n'est pas dans used :
        pour chaque orientation rel de anchored[name] :      ← ancrée sur sa 1re case
            cells ← les cases (r0 + dr, c0 + dc) pour (dr, dc) dans rel
            si une case de cells est hors plateau ou occupée : passer à la suivante
            poser name sur cells                             ← événement « pose »
            chercher(grid, used + name, remaining − 1)
            retirer name de cells                            ← événement « retrait »
```

C'est le [squelette commun](index.md#le-squelette-commun) sans précalcul : les noms sont ceux de
`py_naive.py`, et chacun y a son équivalent (voir [Notations](index.md#notations)).

| Naïf | Squelette commun | Différence |
|---|---|---|
| `grid` | `occ` | une grille de booléens `grid[r][c]` au lieu d'un masque |
| `used` | `used` | un ensemble de noms de pièces au lieu d'un masque de bits |
| `(r0, c0)` | `cell` | la même case, en ligne et colonne : `cell = c0 × 5 + r0` |
| `name`, `rel`, `cells` | `i`, `m` | le placement est construit à la volée au lieu d'être lu dans la table compilée |
| `remaining == 0` | `occ == full` | on compte les pièces qui restent à poser au lieu de comparer au plateau plein |

## En pratique

`naive` explore exactement le même arbre que [`bitmask`](bitmask.md), avec le même nombre de nœuds. Mais chaque nœud
coûte une vérification case par case en Python : il est 22 fois plus lent sur 5 × 6, 14 fois sur 5 × 7 et
encore 5,5 fois sur 5 × 12 (voir [Performances](performances.md)). L'écart mesure ce que rapportent les masques et les
placements précalculés, sans rien changer à la recherche.

Source : `src/pentomino_solver/solvers/py_naive.py`.
