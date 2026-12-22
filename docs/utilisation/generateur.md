# Générateur de cartes

```bash
pentomino generate --level 6 --seed 2024
```

```text
# niveau 6 (6 pièces à placer), plateau 5x10, réserve exacte
# graine 2024, 1 solution(s), effort 18 placements essayés (rust-bitmask-prune)
name: Niveau 6 - graine 2024
use: LNPTXY
. . . . . . F F U U
. . . Z . . . F F U
. Z Z Z . . . F U U
. Z . . . . . . . .
I I I I I . . . . .
```

![La carte générée et son unique solution](../assets/figures/card-example.svg)

## Le niveau

**Niveau = nombre de pièces à placer**, de 3 à 10, comme les niveaux du jeu. Le niveau dit au joueur
combien de pièces il doit trouver ; les autres sont pré-posées.

Pourquoi pas au-delà de 10 : avec 11 pièces à placer sur 5 × 12 (une seule pièce pré-posée), aucune des
30 cartes tirées au hasard dans nos essais n'avait de solution unique ; à 10 pièces, environ 1 sur 10.
Et sans pièce pré-posée du tout, une solution n'est **jamais** unique : les symétries du rectangle
(retournements) en donnent toujours d'autres.

## Comment une carte est fabriquée

1. **Largeur** : imposée (`--width`), sinon tirée au hasard entre niveau + 1 et 12 (pour qu'il reste au
   moins une pièce pré-posée).
2. **Pavage aléatoire** : un backtracking avec élagage dont l'ordre des placements est mélangé donne un
   remplissage complet du plateau 5 × largeur.
3. **Pièces pré-posées** : on garde au hasard `largeur − niveau` pièces de ce pavage.
4. **Réserve** : par défaut **exacte** (ligne `use:` = les pièces retirées) ; avec `--free-pool`,
   **libre** (toutes les pièces qui ne sont pas pré-posées), plus difficile car il faut aussi trouver lesquelles utiliser.
5. **Vérification** : le solveur le plus rapide disponible (rust-bitmask-prune, sinon numba-bitmask-prune, sinon
   bitmask-prune) compte toutes les solutions. La carte est gardée si la solution est **unique**
   (ou s'il y en a au moins une avec `--allow-multiple`) ; sinon on recommence à l'étape 1.
6. Au bout de `--max-attempts` essais (200 par défaut), le générateur abandonne avec un message.

La génération est rapide : moins d'une seconde pour 5 cartes, même au niveau 10.

!!! note "Les grandes largeurs sortent plus souvent aux niveaux élevés"
    Quand la largeur est tirée au hasard, elle est retirée à chaque essai. Une grande largeur laisse plus de
    pièces pré-posées, donc plus de chances d'unicité : aux niveaux 9 et 10, la plupart des cartes font
    5 × 11 ou 5 × 12. Imposez `--width` pour choisir.

## Reproductibilité

Chaque carte a **sa propre graine**, notée dans son nom et en commentaire. Le même appel avec la même
graine redonne exactement la même carte, quel que soit le solveur disponible (le tirage n'utilise que
Python ; le solveur ne sert qu'à vérifier).

```bash
pentomino generate -l 7 -c 5 --seed 42     # 5 cartes ; chacune a sa graine
pentomino generate -l 7 --seed 107420369   # redonne la 2e, seule
```

## L'effort indiqué

Le commentaire `effort N placements essayés` est le nombre de placements essayés par le solveur avec
élagage pour énumérer toutes les solutions. Il est identique pour bitmask-prune, numba-bitmask-prune et rust-bitmask-prune.
L'effort d'une carte se mesure toujours en placements : le générateur refuse un solveur qui compte son
effort dans une autre unité (voir [Mesurer l'effort](../algorithmes/index.md#mesurer-leffort)).
C'est une indication, pas une mesure de difficulté pour un humain : quelques pièces pré-posées suffisent à
rendre la recherche triviale pour l'ordinateur, alors qu'un joueur peut sécher longtemps.

## Depuis Python

```python
from pentomino_solver.generator import generate_cards

for g in generate_cards(level=7, count=3, seed=42):
    print(g.card.name, g.problem.width, g.solutions, g.nodes)
    print(g.to_text())
```

Source : `src/pentomino_solver/generator.py`.
