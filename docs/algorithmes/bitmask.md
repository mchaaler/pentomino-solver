# Masques de bits et élagage (`bitmask`, `bitmask-prune`)

## L'idée

`bitmask` fait la même recherche que [`naive`](naive.md), avec une meilleure représentation : le plateau est un
seul nombre entier, et tous les placements possibles sont calculés d'avance. Tester ou poser une pièce ne demande
plus de parcourir cinq cases, seulement une opération ou deux sur des entiers.

`bitmask-prune` y ajoute un **élagage** : après chaque pose, il vérifie que les zones vides peuvent encore être
remplies, et abandonne aussitôt la branche si ce n'est pas le cas.

## Le plateau est un entier

Avec la [numérotation colonne d'abord](../modelisation.md#numerotation-des-cases), le plateau occupé est
un entier `occ` dont le bit `b` vaut 1 si la case `b` est prise. Chaque placement précalculé `i` est un
masque `m = masks[i]`, et les pièces utilisées tiennent dans un masque de 12 bits `used`
(noms communs à toutes les pages : voir [Notations](index.md#notations)).

| Opération | Calcul |
|---|---|
| le placement chevauche-t-il ? | `m & occ != 0` |
| la pièce est-elle déjà utilisée ? | `used & (1 << pids[i]) != 0` |
| poser | `nocc = occ | m` |
| plateau plein ? | `nocc == full` |
| première case vide à partir de `cell` | avancer `cell` tant que `occ >> cell & 1` |

Seuls les placements de la **tranche CSR** de la première case vide sont essayés
(voir [Placements précalculés](../modelisation.md#placements-precalcules)). Dans l'extrait ci-dessous,
`pbits[i]` est le bit de la pièce du placement `i`, précalculé : `1 << pids[i]`.

```python
def dfs(occ, used, cell):
    while occ >> cell & 1:
        cell += 1
    for i in range(offsets[cell], offsets[cell + 1]):
        m = masks[i]
        if m & occ or used & pbits[i]:
            continue
        nodes += 1
        nocc = occ | m
        if nocc == full:
            solution trouvée
        elif not prune or regions_ok(full & ~nocc, not_row0, not_row4):
            dfs(nocc, used | pbits[i], cell + 1)
```

## L'élagage des régions

Après une pose, les cases vides forment une ou plusieurs **régions connexes**. Une région dont la taille
n'est **pas un multiple de 5** ne pourra jamais être remplie par des pentominos : la branche est perdue,
inutile d'aller plus loin.

![Une région isolée de 4 cases](../assets/figures/pruning.svg)

Le calcul se fait lui aussi sur des entiers, par **remplissage par diffusion** (*flood fill*) :

```python
def regions_ok(free, not_row0, not_row4):
    while free:
        reg = free & -free                       # une case libre (le bit le plus bas)
        while True:                              # on étend la région à ses voisins
            nb = (reg | (reg << 5) | (reg >> 5)  # colonnes voisines
                  | ((reg >> 1) & not_row4)      # case du dessus
                  | ((reg << 1) & not_row0)      # case du dessous
                  ) & free
            if nb == reg:
                break
            reg = nb
        if reg.bit_count() % 5:
            return False
        free &= ~reg
    return True
```

Les décalages et les masques `not_row0` et `not_row4` sont expliqués, avec un exemple, dans
[Modélisation](../modelisation.md#voisins-dune-case-et-masques-not_row0-et-not_row4).

## En pratique

L'élagage coûte un peu de calcul à chaque nœud, mais supprime des sous-arbres entiers. Sur 5 × 7, il retire surtout
des nœuds profonds :

![Placements essayés par profondeur, avec et sans élagage](../assets/figures/depth-5x7.svg)

À la profondeur 7, les deux solveurs posent autant de pièces : ce sont les 5 584 solutions, qu'aucun élagage ne
doit retirer.

En Python, le gain en nœuds (−23 % sur 5 × 7) est presque annulé par le coût du flood fill : la recherche ne prend
que 7 % de temps en moins, et sur 5 × 12 `bitmask-prune` est même 25 % plus lent que `bitmask`. Dans les noyaux
compilés, où le flood fill ne coûte presque rien, l'élagage rend la recherche 1,4 à 1,9 fois plus rapide (voir
[Performances](performances.md)).

Source : `src/pentomino_solver/solvers/py_bitmask.py`.
