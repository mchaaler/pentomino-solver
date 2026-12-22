# Glossaire

Les termes employés dans cette documentation, dans l'interface et dans le code (entre parenthèses).
Les noms de variables des pseudo-codes (`occ`, `used`, `cell`, `i`, `m`…) sont dans
[Notations](../algorithmes/index.md#notations).

**Ancrage (*grounding*)**
:   La première phase de clingo : remplacer les variables des règles par toutes les valeurs que les faits
    permettent, pour obtenir un programme sans variables. Voir
    [Ce que fait clingo](../algorithmes/asp.md#ce-que-fait-clingo).

**Answer set, modèle**
:   Une solution d'un programme logique : un ensemble d'atomes vrais qui respecte toutes les règles. Pour
    `asp`, chaque answer set est un pavage. Voir [Answer Set Programming](../algorithmes/asp.md).

**Apprentissage de conflits (CDCL, *Conflict-Driven Clause Learning*)**
:   La méthode de recherche de clingo et de CP-SAT (et des solveurs SAT) : à chaque impasse, analyser la cause, en tirer
    une contrainte nouvelle qui interdit de la reproduire, et revenir directement au choix responsable.
    Voir [Ce que fait clingo](../algorithmes/asp.md#ce-que-fait-clingo).

**Branche (`branches`)**
:   Une décision de CP-SAT : une variable qu'il fixe sans pouvoir la déduire des contraintes, y compris pendant
    son sondage initial et ses simplifications en cours de recherche. C'est l'unité d'effort du solveur `cpsat`. Voir
    [CP-SAT](../algorithmes/cpsat.md#effort-limit-keep-et-max_nodes).

**Candidat**
:   Pour une case vide, un placement qui la couvre, ne chevauche aucune case occupée et dont la pièce est
    encore disponible. Voir [Les candidats d'une case](../algorithmes/mrv.md#les-candidats-dune-case).

**Carte de défi (`Card`)**
:   Un problème dont certaines pièces sont pré-posées sur le plateau, avec éventuellement une réserve
    imposée. Voir [Le jeu](../modelisation.md#le-jeu) et [Format des cartes](cartes.md).

**Case la plus contrainte, MRV (*Minimum Remaining Values*)**
:   L'heuristique qui remplit d'abord la case vide ayant le moins de candidats, au lieu de la première case
    vide ; une case sans candidat arrête la branche. Utilisée par `bitmask-mrv` et `dlx`. Voir
    [Case la plus contrainte](../algorithmes/mrv.md).

**Choix (`choices`)**
:   Une décision de clingo : un atome qu'il fixe sans pouvoir le déduire des règles. C'est l'unité
    d'effort du solveur `asp`. Voir [Answer Set Programming](../algorithmes/asp.md#effort-limit-keep-et-max_nodes).

**clingo**
:   Le solveur ASP de l'université de Potsdam (projet Potassco) : ancrage puis résolution par apprentissage
    de conflits. Dépendance optionnelle (groupe `asp`). Voir [Answer Set Programming](../algorithmes/asp.md).

**CP-SAT**
:   Le solveur de contraintes d'OR-Tools (Google) : propagation, apprentissage de clauses, redémarrages.
    Dépendance optionnelle (groupe `cpsat`). Voir [CP-SAT](../algorithmes/cpsat.md).

**CSR, tranche CSR (`offsets`)**
:   Le rangement des placements précalculés : tous à la suite, groupés par plus
    petite case (la case de plus petit numéro) ; la tranche `offsets[b]:offsets[b+1]` contient les placements
    dont la plus petite case est `b`. Voir [Placements précalculés](../modelisation.md#placements-precalcules).

**Élagage (*pruning*)**
:   Abandon d'une branche de la recherche dès qu'on sait qu'elle ne peut pas mener à une solution,
    par exemple parce qu'une région vide n'a pas une taille multiple de 5. Voir
    [L'élagage des régions](../algorithmes/bitmask.md#lelagage-des-regions).

**État `(occ, used)`**
:   Ce qui reste à résoudre à un nœud de la recherche : les cases occupées et les pièces utilisées. Deux
    débuts de pavage de même état ont les mêmes complétions. Voir [Mémoïsation](../algorithmes/memo.md).

**Événement**
:   Une étape de la trace : pose, retrait, élagage ou solution. Voir [Format de la trace](trace.md).

**Graine (*seed*)**
:   Le nombre qui fixe le tirage aléatoire du générateur : la même graine redonne la même carte. Voir
    [Reproductibilité](../utilisation/generateur.md#reproductibilite).

**Heuristique de domaine (`#heuristic`)**
:   Une indication donnée à clingo dans le programme : sur quels atomes décider d'abord, et avec quelle
    valeur. Elle change la vitesse, jamais les solutions. Voir
    [Une ligne d'heuristique](../algorithmes/asp.md#une-ligne-dheuristique).

**Masque (*bitmask*)**
:   Un entier qui représente un ensemble de cases : le bit `b` vaut 1 si la case `b` en fait partie.
    Voir [Opérations sur les masques](../modelisation.md#operations-sur-les-masques).

**Matrice de transfert (méthode de la)**
:   Méthode de combinatoire qui compte les pavages d'une bande en avançant le long de la frontière, sans les
    énumérer : chaque profil de frontière est un état. `memo` en est une version paresseuse. Voir
    [Le lien avec la matrice de transfert](../algorithmes/memo.md#le-lien-avec-la-matrice-de-transfert).

**Mémoïsation, cache**
:   Garder le résultat d'un sous-problème déjà résolu pour le réutiliser au lieu de le recalculer. `memo`
    garde le nombre de complétions de chaque état `(occ, used)` (programmation dynamique). Voir
    [Mémoïsation](../algorithmes/memo.md).

**Niveau**
:   Le nombre de pièces que le joueur doit placer sur une carte, de 3 à 10. Voir
    [Le niveau](../utilisation/generateur.md#le-niveau).

**Nœud (`nodes`)**
:   Un placement essayé (posé) pendant la recherche. Le nombre de nœuds mesure l'effort d'un solveur de
    backtracking indépendamment de la machine. Le champ `nodes` porte l'effort de tout solveur, dans son
    **unité d'effort**. Voir [Mesurer l'effort](../algorithmes/index.md#mesurer-leffort).

**Noyau compilé, backend (`kind`)**
:   La partie d'un solveur qui fait la recherche dans un autre langage que Python : Numba ou Rust.
    Voir [Noyaux compilés](../algorithmes/compiles.md).

**Orientation**
:   Une des façons de présenter une pièce, par rotation et retournement : au plus 8 par pièce, 63 en
    tout. Voir [Orientations](../modelisation.md#orientations).

**Pièces pré-posées (`fixed`)**
:   Les pièces présentes sur le plateau dès le départ d'une carte de défi ; elles ne bougent pas.
    À ne pas confondre avec les pièces que le solveur **pose** pendant la recherche.

**Placement (`Placement`)**
:   Une pièce dans une orientation et à une position données sur le plateau.

**Plafond d'effort (`max_nodes`), plafond d'événements (`max_events`)**
:   Limites d'effort : la recherche s'arrête après cet effort, dans l'unité du solveur
    (approximativement pour `cpsat`) ; la trace cesse d'enregistrer
    après ce nombre d'événements.

**Plateau libre**
:   Un problème sans pièce pré-posée : on remplit tout le plateau 5 × N.

**Prérésolution (*presolve*), sondage (*probing*)**
:   Ce que fait CP-SAT avant la recherche : simplifier le modèle, et fixer tour à tour des variables pour voir ce
    qui s'en déduit. Voir [Ce que fait CP-SAT](../algorithmes/cpsat.md#ce-que-fait-cp-sat).

**Problème (`Problem`)**
:   La situation de départ donnée à un solveur : la largeur du plateau, les pièces pré-posées et la réserve.

**Programme logique (ASP)**
:   Des **faits** (ce qui est vrai : cases, pièces, placements) et des **règles** (générer des candidats,
    interdire ce qui n'est pas une solution) ; un solveur comme clingo en calcule les answer sets. Voir
    [Answer Set Programming](../algorithmes/asp.md).

**Recherche complète (`exhausted`)**
:   Le solveur a exploré tout l'espace de recherche : le nombre de solutions est exact. Sinon, il s'est
    arrêté avant (limite de solutions ou plafond d'effort) et le nombre est un minimum.

**Réserve (`allowed`, `pool`)**
:   Les pièces autorisées pour compléter le plateau. **Exacte** : la carte impose les pièces (ligne
    `use:`). **Libre** : toutes les pièces qui ne sont pas pré-posées sont permises.

**Solveur (`Solver`)**
:   Un algorithme de résolution enregistré sous un nom (`naive`, `bitmask-prune`, `bitmask-mrv`, `dlx`, `memo`, `asp`, `cpsat`…). Voir
    [Algorithmes](../algorithmes/index.md).

**Trace (`Trace`)**
:   L'enregistrement de tous les événements d'une recherche, que l'interface rejoue pas à pas. Voir
    [Format de la trace](trace.md).

**Unité d'effort (`effort_unit`)**
:   Ce que compte l'effort (`nodes`) d'un solveur, et donc son plafond (`max_nodes`) : les placements
    essayés pour tous les solveurs de backtracking ; les choix de clingo pour `asp`, les branches de
    CP-SAT pour `cpsat`.
    Deux efforts ne se comparent que s'ils ont la même unité. Voir
    [Mesurer l'effort](../algorithmes/index.md#mesurer-leffort).
