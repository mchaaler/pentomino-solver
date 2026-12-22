# Règles et modélisation

## Le jeu

Katamino se joue avec les **12 pentominos** : toutes les formes de 5 carrés accolés par un côté.
Chaque pièce porte le nom de la lettre qu'elle évoque.

![Les 12 pentominos](assets/figures/pieces.svg)

Le plateau fait **5 lignes** et une largeur réglable de **1 à 12 colonnes**. Un plateau 5 × N se remplit
avec exactement **N pièces** (5N cases), chacune utilisée **au plus une fois**, en les tournant et en les
retournant librement.

- **Plateau libre** : on choisit les N pièces parmi les 12 (ou parmi une réserve donnée).
- **Carte de défi** : certaines pièces sont **pré-posées** : elles sont sur le plateau dès le départ et ne bougent pas ; la carte peut aussi
  imposer les pièces à utiliser pour compléter.

![Une carte de défi et sa solution](assets/figures/card-example.svg)

Dans la suite, on appelle **problème** une situation de départ à résoudre. Il est défini par trois
éléments :

- la **largeur** du plateau ;
- les **pièces pré-posées** (aucune pour un plateau libre) ;
- la **réserve** : les pièces autorisées pour compléter.

Le plateau libre et la carte de défi sont deux cas de problème. C'est toujours un problème que l'on
donne à un solveur (voir [Les objets Python](#les-objets-python)).

## Orientations

En tournant (4 rotations) et en retournant (miroir), une pièce a au plus 8 orientations ; les formes
symétriques en ont moins. Le programme calcule les 8 transformations et supprime les doublons :
il y a **63 orientations** en tout.

![Les 8 orientations du F](assets/figures/orientations-f.svg)

## Numérotation des cases

Les cases sont numérotées **colonne par colonne** : `bit = colonne × 5 + ligne`.

![Numérotation des cases d'un plateau 5×4](assets/figures/numbering.svg){ width="260" }

Ce choix a deux conséquences importantes :

1. **Un plateau est un entier.** Un ensemble de cases est un masque de bits : le bit `b` vaut 1 si la
   case `b` fait partie de l'ensemble (au plus 60 bits pour 5 × 12, donc un `u64`). Tester un
   chevauchement, poser ou retirer une pièce sont des opérations `&`, `|`, `& ~` sur des entiers
   (voir [Opérations sur les masques](#operations-sur-les-masques)).
2. **La « première case vide » est en haut de la colonne la plus à gauche** qui n'est pas pleine.
   La plupart des solveurs de backtracking remplissent cette case en premier : on avance de gauche à droite, ce qui
   crée peu de trous isolés.

### Opérations sur les masques

Ces opérateurs travaillent **bit par bit** : le bit `b` du résultat ne dépend que du bit `b` de chaque
opérande. Sur des ensembles de cases, ce sont les opérations ensemblistes habituelles.

| Opérateur | Nom | Sur les cases | Sert à |
|---|---|---|---|
| `a & b` | ET bit à bit | intersection : cases présentes dans `a` **et** dans `b` | tester un chevauchement |
| `a | b` | OU bit à bit | union : cases présentes dans `a` **ou** dans `b` | poser une pièce |
| `~b` | NON bit à bit | complément : toutes les cases **sauf** celles de `b` | — |
| `a & ~b` | ET NON | différence : cases de `a` **qui ne sont pas** dans `b` | retirer une pièce |

Exemple sur un plateau 5 × 2 (cases 0 à 9). Les masques sont écrits en binaire avec le bit 0 à droite,
et un `_` sépare les deux colonnes (Python accepte cette écriture) : à droite la colonne 0, à gauche
la colonne 1 ; dans chaque groupe, le chiffre de droite est la ligne 0.

```python
occ = 0b00001_00111  # cases occupées : 0, 1, 2 et 5
m1  = 0b00000_11000  # un placement sur les cases 3 et 4
m2  = 0b00001_00100  # un placement sur les cases 2 et 5

occ & m2             # 0b00001_00100 : non nul, m2 chevauche les cases 2 et 5
occ & m1             # 0             : m1 tient dans les cases libres
occ = occ | m1       # 0b00001_11111 : m1 est posé, la colonne 0 est pleine
occ = occ & ~m1      # 0b00001_00111 : m1 est retiré, on revient au départ
```

!!! note "Le `~` en Python"
    En Python, les entiers n'ont pas de taille fixe : `~m1` vaut `-25`, un entier négatif qui a une
    infinité de bits à 1 sur sa gauche. Le résultat de `occ & ~m1` reste correct, car `occ` est positif.
    En Rust, sur un `u64`, l'opérateur s'écrit `!m1`.

### Décalages `<<` et `>>`

Les deux opérateurs de décalage **déplacent tous les bits** d'un masque d'un même nombre de rangs :

| Opérateur | Nom | Sur les bits | Sur les cases | En arithmétique |
|---|---|---|---|---|
| `m << k` | décalage à gauche | chaque bit monte de `k` rangs, des 0 entrent par la droite | la case `b` devient `b + k` | `m × 2ᵏ` |
| `m >> k` | décalage à droite | chaque bit descend de `k` rangs, les `k` bits de droite sont perdus | la case `b` devient `b − k` ; si `b < k`, elle disparaît | `m // 2ᵏ` (division entière) |

« Gauche » et « droite » renvoient à l'écriture binaire, où le bit 0 est **à droite** : décaler à
gauche, c'est ajouter des zéros à droite, comme multiplier par 10 ajoute un zéro en décimal.

```python
m = 0b00110   # cases 1 et 2   (= 6)
m << 1        # 0b01100        : cases 2 et 3   (= 12, soit 6 × 2)
m << 3        # 0b110000       : cases 4 et 5   (= 48, soit 6 × 8)
m >> 1        # 0b00011        : cases 0 et 1   (= 3, soit 6 // 2)
m >> 2        # 0b00001        : case 0 seule   (= 1, soit 6 // 4), case 1 perdue
```

!!! warning "Le nom ne dit pas le sens sur le plateau"
    Avec la numérotation colonne par colonne, `<<` fait aller les cases **vers le bas et vers la
    droite** du plateau, et `>>` **vers le haut et vers la gauche** : l'inverse de ce que suggèrent les
    noms « à gauche » et « à droite ».

Le code utilise surtout trois formes :

| Expression | Valeur | Sert à |
|---|---|---|
| `1 << b` | le masque qui ne contient que la case `b` (ou la pièce `b`) | construire un masque, marquer une pièce utilisée |
| `(1 << n) - 1` | les `n` premiers bits à 1 : cases 0 à `n − 1` | le plateau entier (`full` dans `compiled.py`) |
| `m >> b & 1` | 1 si la case `b` est dans `m`, sinon 0 | chercher la première case vide |

Dans `m >> b & 1`, le décalage passe avant le `&` (en Python comme en Rust) : c'est `(m >> b) & 1`.
On amène le bit `b` au rang 0, puis `& 1` efface tous les autres.

```python
occ = 0b00001_00111   # cases 0, 1, 2 et 5
occ >> 2 & 1          # 1 : la case 2 est occupée
occ >> 3 & 1          # 0 : la case 3 est libre (c'est la première case vide)
1 << 3                # 0b1000 : le masque de la seule case 3
(1 << 10) - 1         # 0b11111_11111 : les 10 cases du plateau 5 × 2
```

!!! note "Python et Rust"
    En Python, `m << k` ne perd jamais de bits : l'entier grandit (`1 << 100` est valide). En Rust,
    sur un `u64`, les bits qui dépassent le rang 63 sont perdus, et un décalage de 64 rangs ou plus est
    une erreur (panique en mode debug). Ici, un plateau a au plus 60 cases et on ne décale que de 1
    ou de 5 : le problème ne se pose pas.

### Voisins d'une case et masques `not_row0` et `not_row4`

L'élagage (voir [Masques de bits et élagage](algorithmes/bitmask.md)) a besoin des voisins de toutes
les cases d'un masque à la fois. Ils s'obtiennent par **décalage** des bits (voir
[Décalages](#decalages-et)) : un seul décalage déplace toutes les cases du masque en même temps.

| Décalage | Effet sur la case `b` | Voisin obtenu |
|---|---|---|
| `m << 5` | `b + 5` | colonne de droite |
| `m >> 5` | `b − 5` | colonne de gauche |
| `m << 1` | `b + 1` | case du dessous |
| `m >> 1` | `b − 1` | case du dessus |

![Les quatre décalages sur un plateau 5×3](assets/figures/shifts.svg)

Les décalages de 5 sont toujours justes. Ce qui sort à gauche du plateau disparaît (les bits
« sous » le bit 0 sont perdus). Ce qui sort à droite est éliminé ensuite par un `&` avec les cases
libres, qui ne contiennent que des cases du plateau.

Les décalages de 1, en revanche, **passent d'une colonne à l'autre** au bord du plateau. La case 4
est en bas de la colonne 0 ; `4 + 1 = 5` est la case du **haut** de la colonne 1, qui n'est pas sa
voisine. De même, `5 − 1 = 4` : le « dessus » de la case 5 serait le bas de la colonne 0.

Les deux masques corrigent ces faux voisins :

- `not_row0` contient toutes les cases **sauf la ligne 0** (le haut). Une case de la ligne 0 n'est
  jamais la case du dessous d'une autre : un résultat de `<< 1` qui tombe en ligne 0 vient forcément
  d'un passage de colonne. On écrit donc `(m << 1) & not_row0`.
- `not_row4` contient toutes les cases **sauf la ligne 4** (le bas). Symétriquement, on écrit
  `(m >> 1) & not_row4`.

Sur le plateau 5 × 2 de l'exemple :

```python
not_row0 = 0b11110_11110  # tout sauf les cases 0 et 5
not_row4 = 0b01111_01111  # tout sauf les cases 4 et 9

m = 0b00000_10000         # la case 4, en bas de la colonne 0
(m << 1) & not_row0       # 0             : la case 5, fausse voisine, est éliminée
(m >> 1) & not_row4       # 0b00000_01000 : la case 3, au-dessus, est conservée
m << 5                    # 0b10000_00000 : la case 9, à droite, voisine directe
```

Ces deux masques sont calculés une fois par `compiled.py`, à partir de la largeur du plateau.

## Placements précalculés

Un **placement** est une pièce dans une orientation et à une position donnée sur le plateau. Avant de
lancer la recherche, le module `compiled.py` calcule une seule fois, pour le problème donné au solveur,
**tous les placements possibles de toutes les pièces de la réserve** : chaque pièce, dans chacune de ses
orientations, à chacune des positions où elle tient dans le plateau. On ne garde que ceux qui ne
chevauchent pas les pièces pré-posées. Chacun est stocké sous forme de masque 64 bits.

Cette liste ne change plus pendant la recherche : à chaque étape, le solveur y puise les placements
compatibles avec les pièces qu'il a posées entre-temps. Ordre de grandeur : 1936 placements pour le plateau
libre 5 × 12, 196 pour la carte de l'exemple [plus bas](#les-objets-python) (plateau 5 × 6, X posé,
réserve de 8 pièces).

Ils sont **triés par leur plus petite case** (la case de plus petit numéro) et indexés au format **CSR** (*compressed sparse row*) :
le tableau `offsets` donne, pour chaque case `b`, la tranche `offsets[b]:offsets[b+1]` des placements
dont la plus petite case est `b`.

Le principe du CSR : au lieu d'une liste de listes (une liste de placements par case), on range tous les
placements **à la suite dans un seul tableau**, groupés par case, et un second tableau, `offsets`,
indique où commence chaque groupe. Il a une case de plus que le plateau : `offsets[b + 1]` marque la fin
du groupe de `b`. Des tableaux plats de nombres sont simples à transmettre à Numba et à Rust.

???+ example "Exemple : plateau 5 × 2, réserve réduite à I et L"
    Ce petit problème artificiel (`Problem(2, allowed=frozenset("IL"))`) n'a que 10 placements.
    Triés par plus petite case, ils donnent :

    | Indice | Pièce | Cases | Plus petite case |
    |---|---|---|---|
    | 0 | I | 0, 1, 2, 3, 4 | 0 |
    | 1 | L | 0, 1, 2, 3, 5 | 0 |
    | 2 | L | 0, 1, 2, 3, 8 | 0 |
    | 3 | L | 0, 5, 6, 7, 8 | 0 |
    | 4 | L | 1, 2, 3, 4, 6 | 1 |
    | 5 | L | 1, 2, 3, 4, 9 | 1 |
    | 6 | L | 1, 6, 7, 8, 9 | 1 |
    | 7 | L | 3, 5, 6, 7, 8 | 3 |
    | 8 | L | 4, 6, 7, 8, 9 | 4 |
    | 9 | I | 5, 6, 7, 8, 9 | 5 |

    On compte les placements de chaque case (4, 3, 0, 1, 1, 1, puis 0 pour les cases 6 à 9) et on
    fait la somme cumulée, en partant de 0 :

    ```python
    offsets = [0, 4, 7, 7, 8, 9, 10, 10, 10, 10, 10]
    ```

    Lecture du tableau :

    | Case `b` | Tranche `offsets[b]:offsets[b+1]` | Placements candidats |
    |---|---|---|
    | 0 | `0:4` | 0 à 3 (le I vertical et trois L) |
    | 1 | `4:7` | 4 à 6 |
    | 2 | `7:7` | aucun : aucun I ni L n'a la case 2 comme plus petite case |
    | 3 | `7:8` | 7 |
    | 4 | `8:9` | 8 |
    | 5 | `9:10` | 9 (le I de la colonne 1) |
    | 6 à 9 | `10:10` | aucun |

    Si la première case vide est la case 1, le solveur n'essaie que les placements 4, 5 et 6, sans
    parcourir les autres.

![Les candidats pour la première case vide](assets/figures/csr-candidates.svg)

Pourquoi c'est suffisant : quand toutes les cases avant `cell` sont remplies et que `cell` est vide,
une pièce qui couvre `cell` ne peut pas couvrir une case plus petite (elles sont toutes occupées). Sa
plus petite case est donc forcément `cell`. Il suffit d'essayer la tranche CSR de `cell`, en écartant
les placements qui chevauchent ou dont la pièce est déjà utilisée.

Ce format compilé (`masks`, `pids`, `offsets` et quelques masques) est **commun à tous les solveurs**,
y compris Numba et Rust qui le reçoivent tel quel ; seul `naive`, qui sert de référence, construit ses
placements à la volée. Tous résolvent donc exactement le même problème.

## Les objets Python

```python
from pentomino_solver import Problem, Placement, get_solver

x = Placement("X", (6, 10, 11, 12, 16))
pb = Problem(6, fixed=(x,), allowed=frozenset("ILNPTUVY"))
res = get_solver("bitmask-prune").solve(pb, limit=None, keep=3)
print(res.count, res.nodes, res.exhausted)
```

`Problem(width, fixed, allowed)`
:   `fixed` : les pièces pré-posées (`Placement(nom, cases)`) ; `allowed` : la réserve
    (`None` = toutes les pièces qui ne sont pas pré-posées). Le constructeur vérifie la largeur, les chevauchements,
    la forme de chaque pièce pré-posée et la taille de la réserve.

`SolveResult`
:   `count` (exact si `exhausted`), `solutions` (au plus `keep`), `nodes` (effort, dans l'unité du solveur),
    `seconds`, `exhausted` (tout l'espace a été exploré).
