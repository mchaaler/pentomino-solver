# Décrire le problème en logique : Answer Set Programming (`asp`)

## L'idée

Les solveurs de backtracking **programment la recherche** : quelle case remplir, dans quel ordre essayer les
placements, quand revenir en arrière. `asp` ne programme rien de tout cela. Il **décrit** le problème
dans un langage logique, l'*Answer Set Programming* (ASP), et confie la recherche à
[clingo](https://potassco.org/clingo/), un solveur ASP écrit en C++.

Un programme ASP est fait de **faits** (ce qui est vrai : les cases, les pièces, les placements) et de
**règles** (ce qu'une solution doit respecter). clingo en calcule les **answer sets** (ou **modèles**) :
les ensembles d'atomes vrais compatibles avec toutes les règles. Ici, chaque answer set est un pavage.

Le problème décrit est exactement celui des autres solveurs : les faits sont produits à partir des
placements compilés (`compile_problem`), et le solveur rend des solutions de la même forme.

## Le programme

Le programme tient en trois règles, plus une indication de recherche. Il est livré avec le paquet, dans
`src/pentomino_solver/solvers/pentomino.lp`, et le voici tel quel :

```prolog
% Katamino as an answer set program, solved by clingo (see asp.py).
%
% Facts generated from the compiled placements (compile_problem):
%   cell(C)          C is an empty cell of the board (bit c*5 + r)
%   pool(K)          piece K may be placed (lower-case letter: f, i, l, ...)
%   placement(P, K)  placement number P puts piece K
%   covers(P, C)     placement P covers cell C
%   low(P, C)        C is the lowest cell of placement P

% Generate: any set of placements of pool pieces.
{ place(P) : placement(P, K), pool(K) }.

% Test: every empty cell is covered exactly once...
:- cell(C), not 1 { place(P) : covers(P, C) } 1.
% ... and every piece is placed at most once.
:- pool(K), 2 { place(P) : placement(P, K) }.

% Search hint (active with --heuristic=Domain): decide first to place a placement whose
% lowest cell comes first, as the backtracking solvers do. It changes the speed, never
% the answers.
#heuristic place(P) : low(P, C). [-C, true]

% A model is a solution: only the chosen placements are shown.
#show place/1.
```

Règle par règle :

`{ place(P) : placement(P, K), pool(K) }.`
:   Une **règle de choix** : on peut choisir n'importe quel sous-ensemble des atomes `place(P)`, pour
    tout placement `P` d'une pièce `K` de la réserve. Sans autre règle, chaque sous-ensemble serait un
    answer set : 2<sup>1 936</sup> candidats sur 5 × 12.

`:- cell(C), not 1 { place(P) : covers(P, C) } 1.`
:   Une **contrainte d'intégrité** (une règle sans tête, introduite par `:-`) : elle élimine tout candidat
    où le corps est vrai. Le corps se lit « `C` est une case libre, et il n'est pas vrai qu'**entre 1 et 1**
    des placements choisis la couvrent ». Chaque case libre est donc couverte **exactement une fois**.

`:- pool(K), 2 { place(P) : placement(P, K) }.`
:   Autre contrainte : aucune pièce de la réserve n'est posée **deux fois ou plus**. Chaque pièce sert au
    plus une fois.

`#heuristic place(P) : low(P, C). [-C, true]`
:   Une **indication de recherche**, pas une règle : elle ne change pas les answer sets, seulement l'ordre
    dans lequel clingo les cherche (voir [Une ligne d'heuristique](#une-ligne-dheuristique)).

`#show place/1.`
:   N'affiche que les placements choisis : un modèle se lit directement comme une liste de placements.

Le nombre de pièces n'apparaît nulle part : couvrir chaque case une fois avec des pentominos impose
d'en poser exactement `width - len(fixed)`. Les pièces pré-posées non plus : leurs cases ne sont pas
des faits `cell`, et les placements qui les chevauchent n'existent pas dans la table compilée.

### Les faits

Le module `src/pentomino_solver/solvers/asp.py` écrit un fait par case libre, par pièce de la réserve et par
placement de la table compilée, avec son numéro `i` (le même indice `i` que dans les autres pages, voir
[Notations](index.md#notations)). Les pièces s'écrivent en minuscules : en ASP, un nom en majuscule est
une variable. Sur le plateau 5 × 1, où seul le I tient debout :

```prolog
cell(0). cell(1). cell(2). cell(3). cell(4).
pool(f). pool(i). pool(l). pool(n). pool(p). pool(t).
pool(u). pool(v). pool(w). pool(x). pool(y). pool(z).
placement(0,i). low(0,0).
covers(0,0). covers(0,1). covers(0,2). covers(0,3). covers(0,4).
```

`low(i, b)` donne la plus petite case `b` du placement `i` (celle de son rang dans le
[CSR](../modelisation.md#placements-precalcules)) ; seule l'heuristique s'en sert. Sur 5 × 12,
il y a 60 cases, 12 pièces et 1 936 placements, soit une douzaine de milliers de faits.

### Générer, définir, tester

Les programmes ASP suivent souvent le schéma **générer, définir, tester** :

- **générer** l'espace des candidats avec des règles de choix (ici, les sous-ensembles de placements) ;
- **définir** des notions auxiliaires à partir des atomes choisis (par exemple « la case `C` est
  couverte ») ;
- **tester** : éliminer les candidats qui ne sont pas des solutions, avec des contraintes d'intégrité.

Katamino n'a pas besoin de la partie « définir » : les **agrégats** `1 { … } 1` et `2 { … }` comptent
directement les placements choisis dans les contraintes. Une version plus bavarde définirait
`covered(C) :- place(P), covers(P, C).`, puis testerait `:- cell(C), not covered(C).` et le
non-chevauchement à part ; après l'ancrage, clingo résout le même problème.

## Ce que fait clingo

clingo travaille en deux temps.

1. **L'ancrage** (*grounding*) remplace les variables par toutes les valeurs que permettent les faits :
   une règle de choix sur 1 936 atomes `place(i)`, une contrainte « exactement un » par case libre, une
   contrainte « au plus un » par pièce. Le programme obtenu n'a plus de variables ; sur 5 × 12, il compte
   15 752 atomes et 17 760 règles, et l'ancrage prend 0,06 s.
2. **La résolution** cherche les answer sets du programme ancré, à la manière d'un solveur SAT moderne
   (*Conflict-Driven Clause Learning*, CDCL) :
   - **propager** : déduire tout ce qui découle des choix déjà faits. Un placement choisi exclut tous ceux
     qui partagent une case ou la même pièce ; une case qui n'a plus qu'un placement possible l'impose ;
   - **choisir** quand plus rien ne se déduit : fixer un atome `place(i)` à vrai ou à faux. C'est un
     **choix**, l'unité d'effort de `asp` ;
   - **apprendre** de chaque impasse (un **conflit**) : analyser la cause, en tirer une contrainte
     nouvelle qui interdit de la reproduire ailleurs, et revenir directement au choix responsable
     (*backjumping*), éventuellement plusieurs niveaux plus haut ;
   - **redémarrer** de temps en temps en gardant les contraintes apprises.

Pour énumérer **tous** les modèles, clingo reprend la recherche après chaque modèle trouvé, sans le
retrouver deux fois. Une solution n'est donc comptée qu'une fois, comme dans les autres solveurs.

### Une recherche, choix par choix

Voici la vraie recherche de la première solution sur le plateau libre 5 × 5, qui a 571 placements au départ. Elle
tient en 7 choix :

![Les 7 choix de clingo jusqu'à la première solution du plateau 5 × 5](../assets/figures/clingo-search.svg)

- **Choix 1 à 3** : chaque placement choisi en exclut beaucoup d'autres par propagation. Après trois choix, il ne
  reste que 35 placements possibles sur 571.
- **Choix 4 à 6** : trois conflits. Les cases marquées d'une croix n'ont plus aucun placement possible. clingo n'en
  essaie aucun : il constate l'impasse, apprend que le placement choisi est à exclure, et passe à un autre choix.
- **Choix 7** : le N convient, et le T est **déduit**, puisque c'est la seule façon de remplir les cases qui
  restent. Il ne compte donc pas comme un choix.

Cet exemple est trop petit pour montrer un retour de plusieurs niveaux ou un redémarrage, qui n'apparaissent que dans
des recherches plus longues.

## Une ligne d'heuristique

Les réglages de clingo comptent beaucoup. Mesures ponctuelles (même machine que
[Performances](performances.md), toutes les solutions du plateau libre, même programme sans ou avec la
ligne `#heuristic`) :

| Réglages | 5 × 6 | 5 × 7 | 5 × 8 |
|---|---|---|---|
| par défaut (`tweety`) | 145 720 choix, 4,77 s | 253 346 choix, 24,0 s | 568 640 choix, 199 s |
| `--configuration=crafty` | 109 180 choix, 0,75 s | 514 521 choix, 4,00 s | 3 314 616 choix, 25,0 s |
| `crafty` + heuristique de domaine (`asp`) | 19 354 choix, 0,27 s | 68 078 choix, 0,98 s | 212 615 choix, 3,12 s |

- La configuration **`crafty`**, prévue pour les problèmes combinatoires « fabriqués », va déjà 6 à 8 fois
  plus vite que la configuration par défaut.
- L'**heuristique de domaine** (option `--heuristic=Domain` et ligne `#heuristic` du programme) fait
  d'abord choisir de **poser** un placement dont la plus petite case vient en premier : c'est l'ordre du
  [squelette commun](index.md#le-squelette-commun), « remplir la première case vide ». Elle divise encore
  le temps par 3 à 8, d'autant plus que le plateau est grand.

L'écart total atteint un facteur 60 sur 5 × 8. L'heuristique ne change pas les solutions, seulement
l'ordre de la recherche : décrire le problème ne dispense pas tout à fait de penser à la façon de le
chercher. Les trois formulations essayées pour les contraintes (agrégat `#count`, règle de choix bornée
`1 { … } 1 :- cell(C).`, contrainte `not 1 { … } 1`) donnent exactement la même recherche une fois
ancrées ; le programme garde la plus lisible.

## Effort, `limit`, `keep` et `max_nodes`

Le contrat de `solve` est celui des autres solveurs (voir [Ajouter un solveur](../ajouter-un-solveur.md)),
avec ces correspondances :

| Paramètre / champ | Côté clingo |
|---|---|
| `nodes` | les **choix** de clingo (`effort_unit = "choices"`), statistique `solving.solvers.choices` |
| `limit` | le nombre de modèles demandés (`0` = tous) |
| `keep` | les premiers modèles reçus, convertis en placements de la table compilée |
| `max_nodes` | aucune option native ne plafonne les choix : un **propagateur** compte les décisions et interrompt la recherche au plafond |
| `exhausted` | clingo a parcouru tout l'espace, sans interruption |
| `extra` | `conflicts`, `restarts`, `atoms` et `rules` (taille du programme ancré), `ground_seconds` |

clingo n'offre qu'une limite voisine, `--solve-limit`, qui compte les **conflits** ou les redémarrages, pas
les choix : elle aurait plafonné une autre grandeur que `nodes`, d'où le propagateur.

Le plafond est exact : le propagateur ne modifie aucune décision (il renvoie celle de clingo), et
l'interruption prend effet juste après la décision qui atteint le plafond. Avec `max_nodes=1000`,
`nodes` vaut 1 000 ; avec un plafond au-dessus de l'effort nécessaire, la recherche est identique à une
recherche sans plafond (mêmes choix, `exhausted` vrai). `seconds` comprend l'ancrage.

Les solutions sont dans l'ordre où clingo les trouve, qui n'est pas celui de `bitmask` ; l'ensemble des
solutions est bien le même (testé sur 5 × 5).

**Pas de trace** (`supports_trace = False`) : la recherche de clingo n'est pas une pile de placements
posés puis retirés. Elle fixe des atomes à vrai **et** à faux, en déduit des dizaines d'un coup, saute
plusieurs niveaux en arrière et redémarre ; les événements « pose / retrait » de la
[trace](../reference/trace.md) ne la décriraient pas.

## Comparaison avec CP-SAT

Le solveur [`cpsat`](cpsat.md) décrit **le même modèle** : une variable booléenne par placement, « exactement un »
par case libre, « au plus un » par pièce. Ce sont l'écriture et le moteur qui changent :

| | ASP (clingo) | CP-SAT |
|---|---|---|
| Écriture du modèle | des règles générales, avec variables, séparées des faits | des boucles Python qui créent chaque contrainte |
| Ancrage | fait par clingo (le programme reste le même pour tous les plateaux) | fait à la main par les boucles |
| Recherche | CDCL (propagation, apprentissage de conflits, redémarrages) | CDCL avec propagateurs de contraintes, prérésolution |
| Indication de recherche | `#heuristic`, dans le programme | `add_decision_strategy`, dans le modèle |
| Effort | choix | branches |
| `max_nodes` | exact (propagateur) | approché (pas de limite de branches) |

Les deux approches partagent l'idée de cette page : **décrire** plutôt que programmer. ASP pousse plus
loin la séparation entre le **problème** (les règles, indépendantes de la taille du plateau) et
l'**instance** (les faits). Les efforts ne se comparent pas : un choix et une branche ne comptent pas la même chose.

## En pratique

Jusqu'à 5 × 8, `asp` se place entre `bitmask` et `bitmask-mrv`, pour une dizaine de lignes de logique au lieu
d'un algorithme écrit à la main. Sur 5 × 12, il met près d'une minute : chaque conflit apprend une contrainte de plus à
propager, et le coût par choix passe de 13 µs sur 5 × 6 à 22 µs. Énumérer toutes les solutions n'est pas le point
fort de CDCL, qui excelle à en trouver **une** ou à prouver qu'il n'y en a pas : la première solution de 5 × 12
arrive en une fraction de seconde. Tous les temps sont dans [Performances](performances.md).

## Limites

- **Dépendance optionnelle** : sans clingo (`uv sync --group asp`, voir
  [Installation](../installation.md#installer-clingo-et-or-tools-solveurs-asp-et-cpsat)), le solveur est marqué indisponible.
- **Énumération lente sur les grands plateaux** (voir plus haut).
- **Pas utilisable par le générateur de cartes**, qui mesure l'effort en placements.

Source : `src/pentomino_solver/solvers/asp.py` et `src/pentomino_solver/solvers/pentomino.lp`.
