# Décrire le problème par des contraintes : CP-SAT (`cpsat`)

## L'idée

Comme [`asp`](asp.md), `cpsat` ne programme pas la recherche : il **décrit** le problème et laisse un
solveur général chercher. Ici, la description est un **modèle de contraintes** : des variables, et des
conditions que leurs valeurs doivent respecter. Le solveur est
[CP-SAT](https://developers.google.com/optimization/cp/cp_solver), celui d'OR-Tools (Google), écrit en C++.

Le problème décrit est exactement celui des autres solveurs : le modèle est construit à partir des
placements compilés (`compile_problem`), et le solveur rend des solutions de la même forme.

## Le modèle

Avec les [notations communes](index.md#notations) (`i` un placement, `b` une case) :

- **variables** : un booléen `x[i]` par placement `i` de la table compilée, vrai si le placement est choisi ;
- **chaque case libre `b`** : *exactement une* variable vraie parmi les placements qui couvrent `b` ;
- **chaque pièce de la réserve** : *au plus une* variable vraie parmi ses placements.

C'est le recouvrement exact, écrit presque mot pour mot. En Python, avec `covering[b]` les variables des
placements qui couvrent `b` et `of_piece[piece]` celles des placements d'une pièce :

```python
x = [model.new_bool_var(f"place_{i}") for i in range(len(cp.placements))]
for candidates in covering.values():
    model.add_exactly_one(candidates)
for candidates in of_piece.values():
    model.add_at_most_one(candidates)
```

Sur 5 × 12, cela fait 1 936 variables et 72 contraintes (60 cases et 12 pièces), construites en 17 ms.

Comme pour `asp`, le nombre de pièces n'est écrit nulle part : couvrir chaque case une fois avec des
pentominos l'impose. Les pièces pré-posées non plus : leurs cases ne sont pas libres, et les placements
qui les chevauchent n'existent pas dans la table compilée.

## Ce que fait CP-SAT

CP-SAT associe la programmation par contraintes et les techniques des solveurs SAT.

1. **La prérésolution** (*presolve*) simplifie le modèle avant la recherche, et **sonde** des variables
   (*probing*) : elle en fixe une, regarde ce qui s'en déduit, puis annule. Ces essais comptent déjà
   comme des branches.
2. **La recherche** répète ensuite :
    - **propager** : un placement choisi exclut tous ceux qui partagent une case ou sa pièce ; une case
      qui n'a plus qu'un placement possible l'impose ;
    - **brancher** quand plus rien ne se déduit : fixer une variable. C'est une **branche**, l'unité
      d'effort de `cpsat` ;
    - **apprendre** de chaque impasse (un **conflit**) : en tirer une **clause**, une condition nouvelle
      qui évite de refaire la même erreur ailleurs, et revenir au choix responsable ;
    - **redémarrer** de temps en temps en gardant les clauses apprises. Avec la stratégie fixe
      décrite plus bas, aucun redémarrage n'a eu lieu dans nos mesures ;
    - **simplifier à nouveau** (*inprocessing*) : de temps en temps, CP-SAT interrompt la recherche pour simplifier
      le modèle à l'aide de ce qu'il a appris. Ce travail compte aussi des branches.

Pour **énumérer**, CP-SAT ajoute après chaque solution une clause qui l'exclut, puis relance la recherche.

### Où passent les branches

CP-SAT ne montre pas ses choix : il ne rend la main qu'à chaque solution trouvée. On ne peut donc pas dessiner sa
recherche étape par étape, comme celle de [clingo](asp.md#une-recherche-choix-par-choix), qui repose sur les mêmes
principes. Mais on peut noter, à chaque solution, combien de branches il a comptées :

![Nombre de solutions trouvées par CP-SAT selon le nombre de branches, sur 5 × 6](../assets/figures/cpsat-branches.svg)

- **Avant la première solution**, 8 767 branches : c'est surtout le sondage de la prérésolution.
- **Les parties montantes** sont l'énumération elle-même : environ 5 branches par solution, soit 9 % du total.
- **Le long palier** est une passe de simplification en cours de recherche : 83 % des branches, sans une seule
  solution. Si on désactive ces passes (`inprocessing_dtime_ratio = 0`), le palier disparaît : il reste 19 901 branches
  au lieu de 110 419, pour les mêmes 2 164 solutions.

Le nombre de branches de `cpsat` mesure donc surtout son travail de préparation, pas la taille de l'arbre exploré.

## Les réglages d'une énumération exacte

Par défaut, CP-SAT cherche **une** solution. Trois paramètres rendent le décompte exact :

| Paramètre | Valeur | Pourquoi |
|---|---|---|
| `enumerate_all_solutions` | `True` | continue après chaque solution, jusqu'à avoir prouvé qu'il n'en reste pas |
| `keep_all_feasible_solutions_in_presolve` | `True` | interdit à la prérésolution d'écarter des solutions réalisables |
| `num_workers` | `1` | l'énumération n'est pas prévue pour la recherche parallèle : plusieurs *workers* peuvent trouver la même solution |

Les deux derniers ne sont pas des précautions théoriques. Sur 5 × 6, qui a 2 164 solutions, CP-SAT en
annonce 925 si la prérésolution peut en écarter ; avec 8 *workers*, un essai a donné 3 368 appels pour
1 699 solutions distinctes. Dans les deux cas, il se déclare « optimal », c'est-à-dire sûr d'avoir fini.

CP-SAT active de lui-même les deux derniers réglages quand on demande l'énumération sans les préciser ; le
solveur les écrit quand même, parce que l'exactitude du décompte en dépend.

Sources : le guide
[*Searching for all solutions*](https://github.com/google/or-tools/blob/stable/ortools/sat/docs/solver.md#searching-for-all-solutions-in-a-satisfiability-model)
et les commentaires de
[`sat_parameters.proto`](https://github.com/google/or-tools/blob/stable/ortools/sat/sat_parameters.proto).

## Une stratégie de décision

Le solveur ajoute une indication au modèle, l'équivalent de la
[ligne d'heuristique d'`asp`](asp.md#une-ligne-dheuristique) :

```python
model.add_decision_strategy(x, cp_model.CHOOSE_FIRST, cp_model.SELECT_MAX_VALUE)
solver.parameters.search_branching = cp_model.FIXED_SEARCH
```

« Prends la première variable encore libre, et essaie d'abord vrai. » Comme les placements sont triés par
plus petite case, CP-SAT décide d'abord de **poser** un placement sur les premières cases : l'ordre du
[squelette commun](index.md#le-squelette-commun). Mesures ponctuelles sur toutes les solutions du plateau libre :

| Recherche | 5 × 6 | 5 × 7 | 5 × 8 |
|---|---|---|---|
| automatique (défaut) | 375 929 branches, 2,47 s | 953 449 branches, 10,47 s | 2 128 945 branches, 25,56 s |
| stratégie fixe (`cpsat`) | 110 419 branches, 0,55 s | 184 396 branches, 1,11 s | 325 891 branches, 3,12 s |

La stratégie change la vitesse (4 à 9 fois plus rapide), jamais les solutions.

## Effort, `limit`, `keep` et `max_nodes`

| Paramètre / champ | Côté CP-SAT |
|---|---|
| `nodes` | les **branches** (`effort_unit = "branches"`), statistique `num_branches`, sondage et simplifications compris |
| `limit` | le rappel (*callback*) appelé à chaque solution arrête la recherche à la dernière demandée |
| `keep` | le rappel convertit les premières solutions en placements de la table compilée |
| `max_nodes` | **approché**, voir ci-dessous |
| `exhausted` | CP-SAT a prouvé qu'il ne reste aucune solution (statut `OPTIMAL` ou `INFEASIBLE`) |
| `extra` | `conflicts`, `restarts`, `propagations`, `build_seconds` (construction du modèle), `solver_seconds` (temps propre à CP-SAT) |

!!! warning "`max_nodes` peut être dépassé"
    Les autres solveurs ne dépassent jamais leur plafond. CP-SAT n'a pas de limite de branches, et ne
    rend la main à Python qu'à chaque solution. Le plafond est donc traduit par deux garde-fous :

    - à chaque solution, le rappel arrête la recherche si le nombre de branches a atteint le plafond ;
    - entre deux solutions, le paramètre `max_number_of_conflicts`, la limite native la plus proche,
      borne le nombre de **conflits** à la valeur du plafond. CP-SAT l'applique à chaque relance, pas au total.

    `nodes` indique toujours les branches réellement comptées, et `exhausted` reste fiable : un arrêt par
    le plafond donne `False`. Un plafond nul ne lance aucune recherche.

L'écart peut être important. Sur 5 × 6 (110 419 branches sans plafond) :

| `max_nodes` | Branches comptées | Solutions trouvées | Recherche complète |
|---|---|---|---|
| 1 | 8 755 | 0 | non |
| 1 000 | 8 767 | 1 | non |
| 20 000 | 104 493 | 686 | non |
| 107 000 | 107 002 | 1 285 | non |
| 1 000 000 | 110 419 | 2 164 | oui |

Il faut environ 8 800 branches pour arriver à la première solution, presque toutes avant le premier conflit :
un plafond plus petit ne peut pas être respecté. Avec 20 000, le plafond tombe pendant la
longue passe de simplification (voir [Où passent les branches](#ou-passent-les-branches)) : aucune solution n'y est
trouvée, donc le rappel n'est jamais appelé.

**Pas de trace** (`supports_trace = False`) : CP-SAT fixe des variables à vrai et à faux, en déduit d'autres
en bloc et saute des niveaux en arrière. Les événements « pose / retrait » de la
[trace](../reference/trace.md) ne décriraient pas cette recherche, et CP-SAT ne la montre pas.

## Ce qu'on gagne, ce qu'on perd

**On gagne la concision.** Le modèle tient en trois idées, sans choix de case, sans pose ni retrait, sans
élagage. Une règle de plus (« le X et le I ne se touchent pas ») serait une contrainte de plus, sans
toucher à la recherche.

**On perd :**

- **le contrôle de la recherche** : on peut suggérer un ordre, pas dire comment propager, quand élaguer ni
  quand s'arrêter exactement ;
- **la trace** : impossible de rejouer le chemin dans l'interface ;
- **la comparaison de l'effort** : une branche n'est ni un placement essayé ni un choix de clingo. Seuls
  les temps et les nombres de solutions se comparent.

## En pratique

`cpsat` met deux fois plus de temps qu'`asp` sur 5 × 6, presque autant sur 5 × 8, et le dépasse sur 5 × 12 (36 s
contre 56 s). Énumérer n'est pas son point fort : chaque solution ajoute une clause et relance la recherche. Trouver
**une** solution de 5 × 12 lui prend un tiers de seconde. Tous les temps sont dans [Performances](performances.md).

La comparaison des deux modèles déclaratifs est dans [Answer Set Programming](asp.md#comparaison-avec-cp-sat).

## Limites

- **Dépendance optionnelle** : sans OR-Tools (`uv sync --group cpsat`, voir
  [Installation](../installation.md#installer-clingo-et-or-tools-solveurs-asp-et-cpsat)), le solveur est
  marqué indisponible.
- **Plafond d'effort approché** (voir [`max_nodes`](#effort-limit-keep-et-max_nodes)).
- **L'ordre des solutions** gardées n'est pas forcément celui des solveurs de backtracking.
- **Pas utilisable par le générateur de cartes**, qui mesure l'effort en placements.

Source : `src/pentomino_solver/solvers/cpsat.py`.
