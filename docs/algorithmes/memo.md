# Compter sans énumérer : la mémoïsation (`memo`)

## L'idée

Le backtracking **énumère** les solutions : il en trouve chacune au bout d'une branche, une par une. Mais
pour les **compter**, il n'est pas nécessaire de les visiter toutes. Deux débuts de pavage différents qui
occupent **les mêmes cases** avec **les mêmes pièces** laissent exactement le même problème à résoudre : le
reste du plateau à remplir avec les pièces restantes. Ils ont donc le même nombre de complétions.

`memo` reprend la recherche de [`bitmask`](bitmask.md) (première case vide, sans élagage des régions)
et garde dans un **cache** le nombre de complétions de chaque **état** `(occ, used)` déjà résolu. Quand la
recherche retombe sur un état connu, elle ajoute ce nombre d'un coup au lieu de redescendre dans le
sous-arbre. C'est de la **programmation dynamique** : chaque sous-problème n'est résolu qu'une fois, et on
échange de la **mémoire** (le cache) contre du **temps** (les sous-arbres évités).

![Deux débuts de pavage différents mènent au même état, dont les 5 complétions ne sont cherchées qu'une fois](../assets/figures/memo-state.svg)

Sur ce plateau libre 5 × 5, P puis W ou W puis P couvrent les mêmes 10 cases, dans deux dispositions
différentes. La première fois, `memo` explore la suite et note le résultat : 5 complétions. La seconde fois, il
ajoute 5 sans rien poser de plus, alors que `bitmask` essaie de nouveau 27 placements pour retrouver ces mêmes
5 complétions.

## Pseudo-code

Notations de la [vue d'ensemble](index.md#notations) ; `cache` associe à un état `(occ, used)` son nombre
de complétions.

```text
compter(occ, used):                 ← renvoie le nombre de complétions de l'état
    si (occ, used) est dans cache : renvoyer cache[occ, used]
    cell ← première case vide
    total ← 0
    pour chaque placement i qui couvre cell :
        m ← masks[i]
        si m & occ ou used & (1 << pids[i]) : passer au suivant
        poser i
        si occ | m == full : total ← total + 1                    ← une solution
        sinon : total ← total + compter(occ | m, used | (1 << pids[i]))
        retirer i
    cache[occ, used] ← total
    renvoyer total
```

C'est le [squelette commun](index.md#le-squelette-commun) auquel on ajoute deux lignes : la consultation
du cache à l'entrée, l'enregistrement à la sortie. Le résultat cherché est `compter(init_occ, init_used)`
(l'état de départ, pièces pré-posées comprises). Un état dont aucune case ne peut être complétée vaut 0 :
il est mis en cache lui aussi, et les impasses ne sont explorées qu'une fois.

Les nœuds (`nodes`) sont, comme pour les autres solveurs, les placements posés : un placement qui mène
à un état déjà en cache compte, le sous-arbre qu'il évite ne compte pas. `extra` donne aussi le nombre
d'**états en cache** (`states`) et de **réutilisations** (`hits`).

## Pourquoi la clé contient `used`

On pourrait croire que les cases occupées suffisent à décrire le sous-problème. Ce n'est pas le cas :
deux débuts de pavage peuvent couvrir les mêmes cases avec **des pièces différentes**, et alors il ne
reste pas les mêmes pièces pour finir. Un cache indexé par `occ` seul réutiliserait le décompte calculé
avec d'autres pièces disponibles : le résultat est faux, trop grand ou trop petit selon les cas.

| Plateau | Clé `(occ, used)` (juste) | Clé `occ` seule (faux) |
|---|---|---|
| 5 × 4 | 200 | 211 |
| 5 × 5 | 856 | 917 |
| 5 × 6 | 2 164 | 2 146 |
| 5 × 8 | 13 632 | 27 656 |

Avec `used`, chaque pièce reste utilisée au plus une fois : c'est la contrainte qui distingue Katamino
d'un simple pavage par des pentominos en nombre illimité.

## Pourquoi la première case vide rend l'état compact

Remplir toujours la **première case vide** (dans l'ordre des bits, colonne par colonne) a une conséquence
utile : toutes les cases avant `cell` sont occupées, et une pièce posée sur `cell` ne dépasse pas
`cell` de plus de 4 colonnes. Les cases occupées après `cell` tiennent donc dans une fenêtre d'une
vingtaine de cases (4 colonnes) : `occ` se résume à la position de `cell` et à ce **profil** de la
frontière. Sur 5 × 12, les 800 323 états en cache ne comptent que **23 684** valeurs de `occ`
différentes ; c'est `used` (jusqu'à 2¹² ensembles de pièces) qui multiplie les états.

Avec un autre ordre (par exemple la case la plus contrainte de [`bitmask-mrv`](mrv.md)), les cases
occupées seraient dispersées sur tout le plateau : beaucoup plus d'états différents, et donc moins de
chances de retomber sur un état déjà vu.

## Le lien avec la matrice de transfert

Compter les pavages d'une bande en avançant colonne par colonne, en ne retenant que le profil de la
frontière, est une méthode classique de combinatoire : la **méthode de la matrice de transfert**. Chaque
profil est un état ; la matrice donne, pour chaque paire de profils, le nombre de façons de passer de l'un
à l'autre ; le nombre de pavages s'obtient par produits de matrices, sans jamais énumérer les pavages.

`memo` en est une version « paresseuse » adaptée à Katamino :

- l'état contient aussi `used` : avec 12 pièces utilisables une fois chacune, la matrice complète aurait
  des millions de lignes, mais la recherche ne visite que les états **atteignables** ;
- la frontière avance case par case (la première case vide), pas colonne par colonne ;
- le cache se remplit en profondeur, au fil de la recherche, au lieu d'être calculé niveau par niveau.

## La mémoire consommée

Le cache garde un entier par état résolu : sur 5 × 12, **800 323** états, soit environ **145 Mio** au pic
(mesuré avec `tracemalloc`, dictionnaire Python de tuples d'entiers). La mémoire croît avec le nombre
d'états, donc à peu près comme le nombre de nœuds : c'est le prix des sous-arbres évités. Seule une petite
partie des états a un décompte non nul (7 881 sur 5 × 12) : l'essentiel du cache sert à ne pas
réexplorer des **impasses**.

## Garder des solutions, `limit` et `max_nodes`

Le contrat de `solve` reste celui des autres solveurs (voir [Ajouter un solveur](../ajouter-un-solveur.md)) :

- **`keep`** : une solution trouvée en fin de branche est gardée comme dans `bitmask`. Quand la
  recherche réutilise un état en cache de décompte non nul, les solutions qu'il contient sont
  **reconstruites** en redescendant dans ce sous-arbre, mais seulement dans les états de décompte non nul :
  aucune impasse n'est réexplorée. Les solutions gardées sont les premières de l'énumération de `bitmask`,
  dans le même ordre.
- **`limit`** : la recherche s'arrête dès que le nombre de solutions trouvées (en fin de branche ou par le
  cache) atteint la limite. `count` ne dépasse jamais `limit` et `exhausted` vaut `False`, comme pour
  les autres solveurs.
- **`max_nodes`** : la recherche s'arrête au plafond ; `count` est le nombre de solutions des sous-arbres
  terminés, une borne inférieure, et `exhausted` vaut `False`.

Dans les deux derniers cas, les états dont l'exploration a été interrompue ne sont **jamais mis en cache** :
leur décompte n'est que partiel, et le réutiliser fausserait le résultat.

## Les versions compilées

`numba-memo` et `rust-memo` font **exactement** la même recherche que `memo` : mêmes nœuds, mêmes états en cache,
mêmes réutilisations, mêmes solutions gardées dans le même ordre (un test le vérifie). Contrairement aux noyaux
[`bitmask`](compiles.md), leurs codes ne sont pas identiques, car les deux langages n'offrent pas les mêmes outils :

| | `rust-memo` | `numba-memo` |
|---|---|---|
| Recherche | récursive, comme en Python | pile explicite, avec le total partiel de chaque état ouvert |
| Cache | table de hachage standard (`HashMap`) | table de hachage écrite à la main dans un tableau |
| Pic mémoire sur 5 × 12 | environ 40 Mio | environ 50 Mio |

En Rust, seule la fonction de hachage de la table est remplacée : celle par défaut protège contre des clés choisies pour
nuire, ce qui est inutile ici.

En Numba, chaque emplacement de la table tient dans deux entiers de 64 bits : `occ`, puis `used` et le décompte réunis.
Un état est rangé à l'emplacement que donne son hachage, ou au premier emplacement libre qui suit (*sondage linéaire*).
La table double de taille dès qu'elle est à moitié pleine. Le dictionnaire de Numba (`typed.Dict`) aurait évité ce
travail, mais il est plus lent : 0,21 s au lieu de 0,17 s sur 5 × 12.

Le pic mémoire est la hausse de celui du processus. Il est trois fois plus bas que pour `memo` (145 Mio), où chaque
état est un tuple d'entiers Python.

## En pratique

| Plateau | Nœuds de `bitmask` | Nœuds de `memo` | Nœuds évités | États en cache |
|---|---:|---:|---:|---:|
| 5 × 6 | 49 956 | 38 590 | 23 % | 32 798 |
| 5 × 7 | 194 603 | 116 522 | 40 % | 95 767 |
| 5 × 8 | 654 296 | 290 752 | 56 % | 224 591 |
| 5 × 12 | 8 387 259 | 1 172 902 | 86 % | 800 323 |

Le gain grandit avec la taille du plateau : sur 5 × 6, peu de débuts de pavage se rejoignent ; sur 5 × 12, la
plupart des sous-arbres ont déjà été résolus. Chaque nœud coûte un peu plus (une consultation du dictionnaire),
mais beaucoup moins que les nœuds évités : `memo` compte les 4 040 solutions de 5 × 12 en 2,6 s, contre une
vingtaine de secondes pour les solveurs `bitmask` en Python. `numba-memo` descend à 0,16 s et `rust-memo` à **0,1 s** :
ce sont les solveurs les plus rapides du projet sur ce plateau (voir [Performances](performances.md)).

## Limites

- **Pas de trace** (`supports_trace = False`). Une réutilisation du cache ajoute d'un coup des solutions
  sans les rejouer : l'invariant de la [trace](../reference/trace.md) « rejouer la trace redonne les
  solutions » ne tiendrait plus. Une piste pour l'interface : un événement « réutilisation du cache » qui
  montrerait l'état reconnu et le nombre de solutions ajoutées d'un coup.
- **Le gain dépend du nombre d'états partagés.** Sur une carte de défi où il reste peu de pièces à poser,
  les débuts de pavage se rejoignent rarement : sur la carte « Exemple 2 » (5 × 6, 8 solutions), `memo`
  pose 132 placements contre 133 pour `bitmask`, pour seulement 4 réutilisations du cache.
- **Pas d'élagage des régions**, pour isoler l'effet du cache ; les deux se combineraient (un état élagué
  vaut 0), mais ce n'est pas l'objet de ce solveur.
- **La mémoire** grandit avec le nombre d'états (voir plus haut).

Source : `src/pentomino_solver/solvers/py_memo.py` ; versions compilées : `nb_memo.py` et `rs_memo.py` dans le même dossier, et
`rust/src/memo.rs`.
