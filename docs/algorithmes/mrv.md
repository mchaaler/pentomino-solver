# Case la plus contrainte d'abord (`bitmask-mrv`)

## L'idée

Les solveurs à masques remplissent toujours la **première case vide**. C'est simple et correct, mais pas
toujours malin : la première case vide a parfois des dizaines de placements possibles alors qu'une autre,
coincée contre un bord ou une pièce, n'en a plus qu'un ou deux.

L'heuristique **MRV** (*Minimum Remaining Values*, « le moins de valeurs restantes ») remplit à chaque étape
la case vide qui a **le moins de candidats** :

- une case qui n'a plus qu'un candidat est remplie tout de suite, sans fausse piste ;
- une case qui n'en a **aucun** prouve que la branche est perdue : on l'abandonne immédiatement.

`bitmask-mrv` garde tout le reste de `bitmask` : les masques `occ` et `used`, la table des placements
compilés, la pose par `occ | m`. Seul change le **choix de la case**. Il n'a pas d'élagage des régions, pour
isoler l'effet de l'heuristique (mais « case sans candidat » est déjà une forme d'élagage).

## Les candidats d'une case

Un **candidat** de la case `b` est un placement `i` qui :

- couvre `b` (`m >> b & 1`) ;
- ne chevauche pas les cases occupées (`m & occ == 0`) ;
- utilise une pièce encore disponible (`used & (1 << pids[i]) == 0`).

La tranche CSR ne suffit plus : elle range les placements par **plus petite case**, ce qui n'est utile que
pour la première case vide (voir [Placements précalculés](../modelisation.md#placements-precalcules)).
Le solveur précalcule donc une seconde table, `covers[b]` : les indices, croissants, de **tous** les
placements qui couvrent la case `b`. Sur le plateau libre 5 × 5, une case de coin a 37 placements qui la
couvrent, la case centrale 251.

## Pseudo-code

Notations de la [vue d'ensemble](index.md#notations) ; `covers[b]` est la table ci-dessus.

```text
chercher(occ, used):
    si occ == full : solution trouvée                 ← événement « solution »
    cell ← la case vide qui a le MOINS de candidats   ← à égalité, la plus petite
    si cell n'a aucun candidat : impasse              ← événement « élagage »
    pour chaque placement i de covers[cell], par i croissant :
        m ← masks[i]
        si m & occ ou used & (1 << pids[i]) : passer au suivant
        poser i                                       ← événement « pose »
        chercher(occ | m, used | (1 << pids[i]))
        retirer i                                     ← événement « retrait »
```

Compter les candidats de chaque case vide à chaque nœud coûte cher ; le code arrête de compter une case dès
qu'elle ne peut plus battre la meilleure trouvée, et s'arrête dès qu'une case n'a aucun candidat. Comme dans
[Masques de bits](bitmask.md), `pbits[i]` est le bit de la pièce du placement `i`, précalculé :
`1 << pids[i]` ; `best` et `best_n` sont la meilleure case trouvée et son nombre de candidats.

```python
def most_constrained(occ, used):
    best, best_n = -1, len(masks) + 1
    free = full & ~occ
    while free:
        low = free & -free                 # la plus petite case libre restante
        free ^= low
        cell = low.bit_length() - 1
        n = 0
        for i in covers[cell]:
            if not masks[i] & occ and not used & pbits[i]:
                n += 1
                if n >= best_n:            # ne battra pas la meilleure
                    break
        if n < best_n:                     # à égalité, la plus petite case gagne
            best, best_n = cell, n
            if n == 0:
                break
    return best, best_n
```

## La recherche saute de case en case

Sur le plateau libre 5 × 5, `bitmask` et `bitmask-mrv` posent d'abord le même F (cases 0, 1, 6, 7, 11).
Ensuite, `bitmask` remplit la case 2, la première case vide, qui a 7 candidats. `bitmask-mrv`, lui, remplit la
case 5 (en haut de la deuxième colonne), coincée entre le F et le bord du plateau : avec 4 candidats, c'est celle
qui en a le moins.

![Nombre de candidats de chaque case vide après la pose du F, et branches ouvertes par chaque choix](../assets/figures/mrv-candidates.svg)

À gauche, les nombres sont des **décomptes de candidats**, pas des numéros de case. À droite, chaque petit plateau
est une branche à explorer ; le point blanc marque la case visée.

`bitmask-mrv` revient ensuite à la case 2, puis saute à la case 16, dans la quatrième colonne.

Dans l'interface, lancez `bitmask-mrv` avec l'enregistrement du chemin : la pièce posée (surlignée) n'avance plus
colonne par colonne de gauche à droite, elle saute d'un bout à l'autre du plateau. Une impasse est
signalée en rouge : la case qui n'a plus aucun candidat, ou toute sa région vide quand celle-ci n'a pas une
taille multiple de 5 (le message affiché avec le plateau le précise alors).

## Chaque solution n'est comptée qu'une fois

Avec la première case vide, l'argument est connu (voir [Backtracking naïf](naive.md)) : dans une solution,
cette case est couverte par **exactement un** placement, donc la solution n'apparaît que sous une seule
des branches. L'argument ne dépend pas de **quelle** case on choisit, seulement du fait qu'elle soit vide :
quelle que soit la case `cell`, les branches « `cell` couverte par le placement `i` » sont
**disjointes** (deux placements différents qui couvrent la même case ne peuvent pas être tous deux dans une
solution) et **complètes** (toute solution qui prolonge l'état courant couvre `cell` par l'un d'eux). Chaque
solution est donc trouvée une fois et une seule, aussi par MRV.

C'est la règle à respecter pour tout solveur (voir [Ajouter un solveur](../ajouter-un-solveur.md)) : brancher
sur **une** case et essayer **tous** les placements qui la couvrent.

## Le même arbre que DLX

[DLX](dlx.md) applique exactement la même heuristique : sa colonne primaire la plus courte est la case vide
qui a le moins de lignes restantes, c'est-à-dire de candidats. Avec les règles suivantes, `bitmask-mrv`
fait **exactement les mêmes mouvements** que `dlx` :

| Règle | `dlx` | `bitmask-mrv` |
|---|---|---|
| candidats d'une case | lignes restantes de la colonne | placements de `covers[cell]` compatibles avec `occ` et `used` |
| égalité | première colonne de l'anneau, donc la plus petite case | plus petite case |
| ordre des candidats | ordre d'insertion des lignes = index dans la table | index croissant |
| case sans candidat | abandon, élagage sur cette case | idem |

Un test (`tests/test_trace.py`) vérifie, sur les plateaux libres 5 × 3 à 5 × 5 et sur les cartes
d'exemple, que les deux solveurs ont le même nombre de nœuds et **des traces identiques**, événement par
événement.

DLX n'est donc « qu'une » structure de données efficace pour cette heuristique : les liens dansants tiennent
à jour le nombre de candidats de chaque case à chaque pose et le rétablissent au retrait, là où
`bitmask-mrv` les recompte entièrement à chaque nœud.

## Compilé, DLX reprend l'avantage

Puisque les deux solveurs parcourent le même arbre, seul le coût d'un nœud les sépare : faut-il **recompter** les
candidats, ou les **tenir à jour** ? En Python, la réponse est faussée par le prix de chaque manipulation de pointeur.
Leurs versions compilées (`numba-bitmask-mrv` et `rust-bitmask-mrv`, `numba-dlx` et `rust-dlx`) permettent de comparer
les deux méthodes elles-mêmes. Temps par nœud, en Rust :

| Plateau | `rust-bitmask-mrv` | `rust-dlx` |
|---|---:|---:|
| 5 × 6 | 0,48 µs | 0,72 µs |
| 5 × 7 | 0,57 µs | 0,70 µs |
| 5 × 8 | 0,67 µs | 0,74 µs |
| 5 × 12 | 1,26 µs | 1,00 µs |

Recompter coûte de plus en plus cher quand le plateau grandit, car il y a plus de cases et plus de placements par
case. Les liens dansants ne touchent que ce qui change : leur coût augmente beaucoup moins, et `dlx` passe devant sur
5 × 12.

## En pratique

Sur les plateaux libres, MRV divise le nombre de nœuds par deux environ, mais compter les candidats coûte cher : sur
5 × 7, un nœud prend environ 2 µs à `bitmask`, 22 µs à `bitmask-mrv` et 57 µs à `dlx`. Le gain ne compense pas, et
`bitmask` reste le plus rapide des trois. En Python, tout recompter revient tout de même moins cher que
les manipulations de pointeurs de DLX (temps mesurés dans [Performances](performances.md)).

Sur les cartes de défi, où les pièces pré-posées créent beaucoup de cases très contraintes, l'arbre peut être bien
plus petit (voir le tableau des cartes dans [DLX](dlx.md#en-pratique)).

Source : `src/pentomino_solver/solvers/py_mrv.py` ; versions compilées : `nb_mrv.py` et `rs_mrv.py` dans le même dossier, et
`rust/src/mrv.rs`.
