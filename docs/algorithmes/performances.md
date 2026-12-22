# Performances

Mesures de `docs/scripts/bench.py` : énumération de **toutes** les solutions du plateau libre,
meilleur de 3 essais pour les noyaux compilés (1 essai pour Python, clingo et CP-SAT), après « chauffe ».
L'effort est dans l'unité de chaque solveur : placements essayés, choix de clingo pour `asp`, ou
branches de CP-SAT pour `cpsat`
(voir [Mesurer l'effort](index.md#mesurer-leffort)) ; seuls les temps se comparent d'une unité à l'autre.

- Machine : Windows 11, 12th Gen Intel(R) Core(TM) i5-12500 à 3,00 GHz — Python 3.14.3 — 2026-12-22.
- Pour refaire les mesures : `uv run python docs/scripts/bench.py` (une quinzaine de minutes), puis
  `uv run python docs/scripts/figures.py` pour les graphiques. Avec `-w` (par exemple `bench.py -w 6 7`), seuls ces
  plateaux sont mesurés ; les résultats des autres sont conservés.

## Temps de calcul

| Solveur | Moteur | 5 × 6 | 5 × 7 | 5 × 8 | 5 × 12 |
|---|---|---:|---:|---:|---:|
| `naive` | python | 1,36 s | 4,43 s | 12,57 s | 92,66 s |
| `bitmask` | python | 61,3 ms | 323,2 ms | 1,14 s | 16,83 s |
| `bitmask-prune` | python | 56,6 ms | 299,1 ms | 1,04 s | 21,02 s |
| `bitmask-mrv` | python | 314,6 ms | 2,01 s | 6,87 s | 190,05 s |
| `dlx` | python | 1,31 s | 5,10 s | 17,44 s | 374,19 s |
| `memo` | python | 55,0 ms | 202,7 ms | 519,3 ms | 2,59 s |
| `numba-bitmask` | numba | 2,8 ms | 10,9 ms | 39,7 ms | 716,6 ms |
| `numba-bitmask-prune` | numba | 1,5 ms | 5,7 ms | 22,2 ms | 503,2 ms |
| `numba-bitmask-mrv` | numba | 12,9 ms | 59,7 ms | 233,9 ms | 6,83 s |
| `numba-dlx` | numba | 14,8 ms | 54,7 ms | 187,8 ms | 4,10 s |
| `numba-memo` | numba | 4,9 ms | 13,0 ms | 33,5 ms | 164,9 ms |
| `rust-bitmask` | rust | 2,7 ms | 11,0 ms | 40,1 ms | 719,8 ms |
| `rust-bitmask-prune` | rust | 1,4 ms | 5,8 ms | 22,6 ms | 504,4 ms |
| `rust-bitmask-mrv` | rust | 11,2 ms | 51,7 ms | 204,3 ms | 6,01 s |
| `rust-dlx` | rust | 16,8 ms | 63,3 ms | 226,0 ms | 4,73 s |
| `rust-memo` | rust | 3,4 ms | 8,6 ms | 20,6 ms | 100,7 ms |
| `asp` | clingo | 242,0 ms | 866,2 ms | 2,88 s | 55,55 s |
| `cpsat` | ortools | 560,6 ms | 1,08 s | 3,01 s | 35,70 s |

Nombre de solutions : 2 164 sur 5 × 6, 5 584 sur 5 × 7, 13 632 sur 5 × 8, 4 040 sur 5 × 12.

![Temps sur 5×7](../assets/figures/bench-5x7.svg)

![Temps sur 5×12](../assets/figures/bench-5x12.svg)

## Effort

Les solveurs d'une même ligne parcourent le même arbre : leur effort est identique.

| Solveurs | Unité | 5 × 6 | 5 × 7 | 5 × 8 | 5 × 12 |
|---|---|---:|---:|---:|---:|
| `naive`, `bitmask`, `numba-bitmask`, `rust-bitmask` | placements | 49 956 | 194 603 | 654 296 | 8 387 259 |
| `bitmask-prune`, `numba-bitmask-prune`, `rust-bitmask-prune` | placements | 39 547 | 150 052 | 507 854 | 7 233 413 |
| `bitmask-mrv`, `dlx` et leurs versions Numba et Rust | placements | 23 304 | 90 189 | 306 671 | 4 754 112 |
| `memo`, `numba-memo`, `rust-memo` | placements | 38 590 | 116 522 | 290 752 | 1 172 902 |
| `asp` | choix | 19 354 | 68 078 | 212 615 | 2 552 171 |
| `cpsat` | branches | 110 419 | 184 396 | 325 891 | 543 022 |

## Ce qu'on en retient

- **Le langage domine** : à algorithme égal (mêmes nœuds), Numba et Rust vont 22 à 30 fois plus vite que
  Python sans élagage, 38 à 52 fois avec ; `numba-memo` va 11 à 16 fois plus vite que `memo` et `rust-memo` 16 à 26 fois,
  les noyaux `bitmask-mrv` 24 à 39 fois, les noyaux `dlx` 77 à 93 fois. Numba et Rust sont à égalité
  sur `bitmask`, et à 20 % près sur `bitmask-mrv` et `dlx` : le code est le même, et les deux compilent via LLVM.
  Pour `memo`, dont le cache est programmé différemment, Rust est 1,4 à 1,6 fois plus rapide.
- **L'élagage paie surtout en code compilé** : il y rend la recherche 1,4 à 1,9 fois plus rapide. En Python, le
  flood fill coûte presque autant qu'il fait gagner : 7 à 9 % de temps en moins jusqu'à 5 × 8, mais 25 % en plus
  sur 5 × 12, où il n'évite que 14 % des nœuds.
- **La case la plus contrainte ne suffit pas sur le plateau libre** : `dlx` et `bitmask-mrv` posent environ
  deux fois moins de placements que `bitmask`, mais chaque nœud coûte 33 à 46 fois plus cher pour `dlx`, 11 à 20 fois
  pour `bitmask-mrv`. Compilés, ils restent 4 à 10 fois plus lents que `bitmask` dans le même langage.
- **Python pénalisait surtout `dlx`** : il y est 2 à 4 fois plus lent que `bitmask-mrv`, pour le même arbre. Une fois
  compilés, les deux se valent jusqu'à 5 × 8, et `dlx` passe devant sur 5 × 12 (4,1 à 4,7 s contre 6,0 à 6,8 s).
- **`memo` change d'algorithme plutôt que de langage** : c'est le plus rapide des solveurs Python, et son
  avance grandit avec le plateau. Sur 5 × 12, il évite 86 % des nœuds de `bitmask` et va 6,5 fois plus
  vite que lui ; les noyaux compilés sans cache n'y sont plus que 4 à 5 fois plus rapides que `memo`.
- **Le meilleur algorithme et le meilleur langage s'additionnent** : `rust-memo` compte les 4 040 solutions de
  5 × 12 en un dixième de seconde, 5 fois plus vite que `rust-bitmask-prune` ; `numba-memo`, en 0,16 s, 3 fois plus
  vite que `numba-bitmask-prune`. Sur les petits plateaux, le cache sert
  peu : `rust-memo` est 2,4 fois plus lent sur 5 × 6, et l'égalité arrive vers 5 × 8.
- **Les solveurs déclaratifs restent dans la course** sans qu'on ait programmé la recherche. Jusqu'à 5 × 8,
  `asp` et `cpsat` sont 2,5 à 9 fois plus lents que `bitmask`, mais 2 à 6 fois plus rapides que `dlx`. `asp`
  est devant sur les petits plateaux, `cpsat` le rejoint sur 5 × 8 et le dépasse sur 5 × 12. Énumérer
  **toutes** les solutions n'est pas leur terrain naturel : ils excellent à en trouver **une**, ou à prouver
  qu'il n'y en a pas.

Le détail de chaque explication est dans la page du solveur (voir [la vue d'ensemble](index.md)).

Les nombres de solutions incluent les solutions symétriques : le 5 × 12 a 4 040 solutions, soit 1 010 à
rotation et symétrie près (chaque pavage a 4 images par les symétries du rectangle).
