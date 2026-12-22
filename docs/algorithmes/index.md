# Algorithmes

Résoudre Katamino, c'est un problème de **recouvrement exact** : choisir des placements qui couvrent
chaque case exactement une fois, avec chaque pièce au plus une fois. Les solveurs actuels font presque tous une
**recherche en profondeur avec retour arrière** (*backtracking*) : ils diffèrent par la représentation
du plateau, l'ordre d'exploration, l'élagage et le langage d'exécution. `memo` fait la même recherche mais
**compte** au lieu d'énumérer, en mémoïsant les sous-problèmes (programmation dynamique). `asp` et
`cpsat` sont **déclaratifs** : ils décrivent le problème, l'un par un programme logique, l'autre par des
contraintes, et délèguent la recherche à un solveur général (clingo, CP-SAT). La colonne « Paradigme » distingue ces approches, et l'effort d'un solveur déclaratif se compte
dans une autre unité (voir [Mesurer l'effort](#mesurer-leffort)).

| Solveur | Paradigme | Famille | Langage | Élagage | Trace | Page |
|---|---|---|---|---|---|---|
| `naive` | backtracking | sur grille | Python | non | oui | [Backtracking naïf](naive.md) |
| `bitmask` | backtracking | sur masques de bits | Python | non | oui | [Masques de bits](bitmask.md) |
| `bitmask-prune` | backtracking | idem | Python | régions | oui | [Masques de bits](bitmask.md#lelagage-des-regions) |
| `bitmask-mrv` | backtracking | masques de bits, case la plus contrainte (MRV) | Python | case sans candidat | oui | [Case la plus contrainte](mrv.md) |
| `dlx` | backtracking | Algorithm X, Dancing Links | Python | colonne la plus contrainte | oui | [DLX](dlx.md) |
| `memo` | programmation dynamique | masques de bits, mémoïsation des états `(occ, used)` | Python | non | non | [Mémoïsation](memo.md) |
| `numba-bitmask`, `numba-bitmask-prune` | backtracking | masques de bits | Numba (JIT) | non / régions | non | [Noyaux compilés](compiles.md) |
| `rust-bitmask`, `rust-bitmask-prune` | backtracking | masques de bits | Rust (PyO3) | non / régions | non | [Noyaux compilés](compiles.md) |
| `numba-bitmask-mrv`, `rust-bitmask-mrv` | backtracking | même recherche que `bitmask-mrv` | Numba, Rust | case sans candidat | non | [Case la plus contrainte](mrv.md#compile-dlx-reprend-lavantage) |
| `numba-dlx`, `rust-dlx` | backtracking | même recherche que `dlx` | Numba, Rust | colonne la plus contrainte | non | [DLX](dlx.md) |
| `numba-memo`, `rust-memo` | programmation dynamique | même recherche que `memo` | Numba, Rust | non | non | [Mémoïsation](memo.md#les-versions-compilees) |
| `asp` | Answer Set Programming | programme logique, résolu par clingo | ASP (clingo, C++) | propagation, apprentissage de conflits | non | [Answer Set Programming](asp.md) |
| `cpsat` | programmation par contraintes | modèle booléen, résolu par CP-SAT | Python (OR-Tools, C++) | propagation, apprentissage de clauses | non | [CP-SAT](cpsat.md) |

## Notations

Les pseudo-codes et les extraits de code de ces pages emploient les mêmes noms, qui sont ceux du code
des solveurs (Python, Numba et Rust). Les mots-clés du pseudo-code restent en français (`si`,
`pour chaque`, `tant que`).

| Nom | Sens |
|---|---|
| `b` | un numéro de case quelconque : `b = c × 5 + r` (voir [Numérotation des cases](../modelisation.md#numerotation-des-cases)) |
| `r`, `c` | ligne et colonne **du plateau** |
| `occ` | masque des cases occupées ; `nocc = occ | m` après une pose |
| `used` | masque des pièces utilisées (bit `p` pour la pièce n° `p`) |
| `full` | masque du plateau entier ; `occ == full` : plateau plein |
| `free` | masque des cases libres, `full & ~occ` |
| `cell` | la case visée : la première case vide (la case la plus contrainte pour `bitmask-mrv`) |
| `i` | indice d'un placement dans la table compilée (`compile_problem(problem).placements`) |
| `m` | masque du placement `i` : `masks[i]` |
| `pids[i]` | numéro de la pièce du placement `i` ; son bit dans `used` est `1 << pids[i]` |
| `depth` | niveau de la recherche : le nombre de pièces posées par le solveur |
| `nodes` | effort de la recherche ; pour le backtracking, nombre de placements essayés (voir [Mesurer l'effort](#mesurer-leffort)) |
| `k` | réservé au nombre de rangs d'un décalage (`m << k`) |

DLX garde le vocabulaire de Knuth (lignes et colonnes d'une matrice) ; pour ne pas les confondre avec
celles du plateau, ses pseudo-codes écrivent `row` et `col` (voir [Dancing Links](dlx.md)).

## Le squelette commun

```text
chercher(occ, used):
    si occ == full : solution trouvée
    cell ← première case vide
    pour chaque placement i qui couvre cell :
        m ← masks[i]
        si m & occ ou used & (1 << pids[i]) : passer au suivant
        poser i                                           ← événement « pose »
        si la position n'est pas manifestement perdue :   ← sinon « élagage »
            chercher(occ | m, used | (1 << pids[i]))
        retirer i                                         ← événement « retrait »
```

Les solveurs à masques (`bitmask` et ses versions Numba et Rust) suivent ce squelette à la lettre ; `memo` et ses versions compilées y ajoutent un
cache du nombre de complétions de chaque état. Le naïf représente
`occ` par une grille et `used` par un ensemble de noms ; `bitmask-mrv` et DLX choisissent une autre case
que la première case vide. Les rôles restent les mêmes.

Les événements entre guillemets sont exactement ceux de la [trace](../reference/trace.md) que l'interface
rejoue. Voici les 12 premiers événements de `bitmask-prune` sur le plateau libre 5 × 5 :

![Les premiers pas du backtracking sur 5×5](../assets/figures/backtracking-5x5.svg)

Après la pose du N (4), il reste une région vide de 4 cases : ce n'est pas un multiple de 5,
aucune combinaison de pentominos ne peut la remplir, la branche est abandonnée (5) et le N est retiré (6).
Même scénario avec le V (7 à 9), qui isole une case seule.

## Mesurer l'effort

Chaque solveur compte son **effort** (`nodes`) dans une **unité** qu'il déclare (`effort_unit`) ; le
plafond `max_nodes` s'exprime dans la même unité. C'est la mesure « indépendante de la machine », mais
elle ne se compare qu'entre solveurs **de même unité** :

| Unité | Libellé | Ce qui est compté | Solveurs |
|---|---|---|---|
| `placements` | placements essayés | les placements posés pendant la recherche (les **nœuds** de l'arbre) | tous les solveurs de backtracking, `memo` et ses versions compilées |
| `branches` | branches | les décisions de branchement de CP-SAT, celles de son sondage initial et de ses simplifications comprises | `cpsat` |
| `choices` | choix | les décisions de clingo (les littéraux qu'il fixe sans pouvoir les déduire) | `asp` |

Un solveur déclaratif ne pose pas de placements un par un : il propage des contraintes, apprend de ses
échecs et ne branche que lorsqu'il ne peut plus déduire. Ses branches ne correspondent à aucun nœud de
l'arbre du backtracking ; comparer « 300 branches » à « 90 000 placements » n'aurait pas de sens. Entre
paradigmes, seuls le temps et le nombre de solutions se comparent. `pentomino bench` et l'onglet
**Comparer** de l'interface regroupent donc les solveurs par unité d'effort.

Entre solveurs de backtracking, tous en placements essayés :

- `naive`, `bitmask`, `numba-bitmask` et `rust-bitmask` parcourent **le même arbre** : même nombre de nœuds, seul le temps
  par nœud change ;
- l'**élagage** coupe des branches : moins de nœuds (de 194 603 à 150 052 sur 5 × 7) ;
- **DLX** et **`bitmask-mrv`** choisissent à chaque étape la case la plus contrainte : un arbre beaucoup
  plus petit (90 189 nœuds sur 5 × 7), le **même** pour les deux et pour leurs versions compilées, mais chaque nœud
  coûte plus cher ;
- **`memo`** (et ses versions compilées, à l'identique) parcourt l'arbre de `bitmask` mais saute les sous-arbres d'un état déjà résolu : 116 522 nœuds
  sur 5 × 7, et seulement 1 172 902 au lieu de 8 387 259 sur 5 × 12.

Le plafond `max_nodes` est exact pour tous les solveurs, sauf `cpsat` où il est approché
(voir [CP-SAT](cpsat.md#effort-limit-keep-et-max_nodes)).

Les temps et les efforts de tous les solveurs sont dans [Performances](performances.md).
