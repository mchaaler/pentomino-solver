# Dancing Links (`dlx`)

## L'idée

Katamino est un cas particulier d'un problème général, le **recouvrement exact** : choisir des éléments qui, ensemble,
couvrent chaque contrainte exactement une fois. `dlx` traduit le jeu dans ce cadre, puis lui applique une méthode de
Donald Knuth qui ne sait rien des pièces ni du plateau. Elle repose sur deux idées :

- remplir d'abord la case **la plus contrainte**, au lieu de la première case vide (*Algorithm X*) ;
- ranger les données pour que le **retour arrière** ne coûte presque rien (*Dancing Links*).

## Le problème comme une matrice

On écrit le problème sous la forme d'une matrice de 0 et de 1, dont on cherche un ensemble de **lignes** qui contient
un 1 **exactement une fois** dans chaque colonne :

- une **ligne** par placement possible ;
- une **colonne primaire** par case vide du plateau : elle doit être couverte exactement une fois ;
- une **colonne secondaire** par pièce de la réserve : couverte **au plus** une fois (sur un plateau
  5 × N, on n'utilise pas forcément toutes les pièces disponibles).

Voici la matrice complète d'un petit problème (5 × 3 avec trois pièces) : 44 placements, 15 cases,
3 pièces. Les lignes sur fond vert forment une solution : chaque case est couverte une fois.

![Matrice de recouvrement exact](../assets/figures/dlx-matrix.svg)

## Algorithm X

L'algorithme X de Knuth est un backtracking sur cette matrice :

```text
X():
    s'il ne reste aucune colonne primaire : solution
    col ← la colonne primaire qui a le MOINS de lignes   ← « la plus contrainte »
    si col n'a aucune ligne : impasse                    ← événement « élagage »
    couvrir col
    pour chaque ligne row qui a un 1 dans col :
        choisir row ; couvrir toutes les autres colonnes de row
        X()
        découvrir ces colonnes ; annuler row
    découvrir col
```

`col` et `row` désignent une colonne et une ligne **de la matrice** : une colonne est une case (ou une
pièce), une ligne est un placement. Ce ne sont pas les `c` et `r` du plateau (voir
[Notations](index.md#notations)).

**Couvrir** une colonne, c'est la retirer de la matrice avec toutes les lignes qui la touchent
(elles deviennent incompatibles avec le choix courant).

Choisir la colonne qui a le moins de lignes, c'est l'heuristique de la
[case la plus contrainte](mrv.md) : l'arbre est beaucoup plus petit, 90 189 nœuds sur 5 × 7 au lieu de 194 603.
Elle ne dépend pas des liens dansants : `bitmask-mrv` l'applique sur les masques de bits et parcourt
[exactement le même arbre](mrv.md#le-meme-arbre-que-dlx).

## Les « liens dansants »

L'algorithme passe son temps à couvrir et découvrir des colonnes. Pour que ce soit rapide, on ne stocke pas la matrice
entière, presque vide, mais seulement ses **1**. Chaque 1 est un **nœud** relié à ses quatre voisins : à gauche et
à droite dans sa ligne, au-dessus et en dessous dans sa colonne.

### Les tableaux `L`, `R`, `U`, `D`, `C`, `S` et `ROW`

Voici une matrice jouet, avec des pièces inventées : 3 cases, 2 pièces et 4 placements. Le placement 0, par
exemple, pose la pièce P sur les cases 0 et 2 : il a donc trois nœuds, 6, 7 et 8.

![Les nœuds d'une petite matrice, et ce que les tableaux contiennent pour le nœud 7](../assets/figures/dlx-links.svg)

Un nœud n'est qu'un **numéro**. En haut, en bleu, les **en-têtes** : un par colonne, plus la racine (0), le point de
départ. Tout ce qu'on sait d'un nœud est rangé dans des tableaux, à l'indice de son numéro :

| Tableau | Nom | Ce que contient la case `x` du tableau | Pour le nœud 7 |
|---|---|---|---|
| `L` | *left* | le nœud à gauche de `x` | 6 |
| `R` | *right* | le nœud à droite | 8 |
| `U` | *up* | le nœud au-dessus | 3 (l'en-tête) |
| `D` | *down* | le nœud en dessous | 14 |
| `C` | *column* | l'en-tête de la colonne de `x` | 3 (la case 2) |
| `ROW` | *row* | le placement auquel `x` appartient | 0 |

`S` (*size*) ne sert que pour les en-têtes : `S[3] = 2` signifie que la colonne 3 contient deux nœuds, donc que
**deux placements** peuvent encore couvrir la case 2. C'est ce que l'algorithme compare pour trouver la case la plus
contrainte.

Deux détails que la figure simplifie ou laisse deviner :

- Les listes sont **circulaires** : après le dernier nœud d'une ligne ou d'une colonne, on revient au premier
  (`R[8] = 6`, `D[14] = 3`). Ces liens de retour ne sont pas dessinés.
- Les en-têtes des **pièces** ne sont pas reliés à la racine : l'algorithme choisit la prochaine colonne en partant de
  la racine, il ne choisit donc jamais une pièce, seulement une case.

### Retirer un nœud, puis le remettre

Retirer un nœud `x` d'une liste, c'est relier ses deux voisins entre eux :

```python
L[R[x]] = L[x]; R[L[x]] = R[x]
```

La première instruction se lit : « le voisin de gauche de mon voisin de droite est désormais mon voisin de gauche ».
Les pointeurs de `x` lui-même ne changent pas. Pour le remettre en place, il suffit donc de dire à ses deux voisins
qu'il est revenu :

```python
L[R[x]] = x; R[L[x]] = x
```

![Un nœud x retiré d'une liste doublement chaînée, puis remis en place grâce à ses propres pointeurs](../assets/figures/dancing-links.svg)

Les flèches du haut sont les pointeurs `R`, celles du bas les pointeurs `L` ; en couleur, ceux que l'étape modifie.
À l'étape 2, plus aucun nœud ne mène à `x`, mais `x` se souvient de ses deux voisins (en pointillés). Dans une
colonne, on fait la même chose avec `U` et `D`.

C'est l'astuce de Knuth (*Dancing Links*, 2000) : le retour arrière n'a rien à sauvegarder ni à recopier. Il suffit de
remettre les nœuds dans l'ordre inverse de leur retrait.

### Couvrir une colonne

Couvrir la colonne de la case 0, dans la matrice jouet, enchaîne ces retraits :

![La même matrice après avoir couvert la colonne de la case 0](../assets/figures/dlx-cover.svg)

1. L'en-tête 1 est retiré de la liste des en-têtes, avec `L` et `R` : la case 0 n'est plus à couvrir.
2. Les placements 0 et 1 couvrent tous deux cette case. Leurs **autres** nœuds (7 et 8, 10 et 11) sont retirés de
   leurs colonnes, avec `U` et `D`.
3. À chaque nœud retiré, le `S` de sa colonne diminue de 1 (en rouge) : il ne reste qu'un placement possible pour la
   case 1, et un pour la case 2.

En pointillés, tout ce qu'on ne peut plus atteindre. Rien n'est effacé pour autant : découvrir la colonne refait
le chemin à l'envers et rétablit la matrice de départ.

## En pratique

Moins de nœuds, mais chaque nœud manipule beaucoup de pointeurs en Python : `dlx` est environ 16 fois plus lent que
`bitmask` sur 5 × 7, et 2 à 4 fois plus lent que `bitmask-mrv`, qui recompte pourtant les candidats à chaque nœud
(voir [Performances](performances.md)).

Les versions compilées, `numba-dlx` et `rust-dlx`, gardent les mêmes tableaux et parcourent le même arbre, 77 à 93 fois
plus vite. `dlx` est le solveur qui gagne le plus à quitter Python : il rejoint alors `bitmask-mrv`, et
[le dépasse sur 5 × 12](mrv.md#compile-dlx-reprend-lavantage). Il reste 5 à 7 fois plus lent que `bitmask` compilé.

Sur les **cartes de défi**, l'heuristique réduit souvent beaucoup l'arbre, mais pas toujours face à
l'élagage des régions. Nœuds pour énumérer toutes les solutions des 5 cartes de
`pentomino generate -l 7 -c 5 --seed 42` :

| Carte (graine) | Plateau | `dlx` | `bitmask` | `bitmask-prune` |
|---|---|---|---|---|
| 478163327 | 5 × 12 | **12** | 38 | 34 |
| 107420369 | 5 × 9 | 132 | 161 | **64** |
| 1181241943 | 5 × 9 | 90 | 102 | **83** |
| 1051802512 | 5 × 10 | **112** | 270 | 197 |
| 958682846 | 5 × 11 | **72** | 564 | 439 |

DLX explore le plus petit arbre sur 3 cartes sur 5 ; `bitmask-prune` l'emporte sur les deux autres. Un arbre plus petit ne
suffit pourtant pas à gagner du temps : il faut d'abord construire la matrice, et chaque nœud coûte plus cher. En Rust, `rust-dlx` met 25 à 130 µs par carte, `rust-bitmask-prune` 9 à 17 µs.

Source : `src/pentomino_solver/solvers/py_dlx.py` ; versions compilées : `nb_dlx.py` et `rs_dlx.py` dans le même dossier, et
`rust/src/dlx.rs`.
