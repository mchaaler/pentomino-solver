# Ligne de commande

Toutes les commandes passent par `pentomino`, lancé avec `uv run pentomino …` (voir
[Installation](../installation.md)).

| Commande | Rôle |
|---|---|
| `solvers` | liste les solveurs et leur disponibilité |
| `solve` | résout un plateau libre ou une carte et affiche les solutions |
| `bench` | compare les solveurs sur un même problème |
| `cards` | résout toutes les cartes d'un fichier |
| `trace` | enregistre le chemin de résolution (JSON) |
| `generate` | génère des cartes de défi d'un niveau donné |
| `ui` | lance l'interface web |

## Désigner le problème

`solve`, `bench` et `trace` acceptent les mêmes options :

| Option | Sens |
|---|---|
| `-w, --width N` | plateau libre 5 × N |
| `-p, --pieces FILNP…` | réserve restreinte (défaut : les 12 pièces) |
| `--card fichier.txt` | une carte de défi (voir [Format des cartes](../reference/cartes.md)) |
| `--name "Nom"` | la carte à prendre quand le fichier en contient plusieurs |

Avec `--card`, la réserve est celle de la carte : `-w` et `-p` sont ignorés.

## Exemples

Pour alléger, les exemples écrivent `pentomino` seul : tapez `uv run pentomino` à la place, ou
activez d'abord l'environnement du projet (`.venv\Scripts\activate` sous Windows,
`source .venv/bin/activate` sous Linux).

```bash
# 3 solutions du plateau libre 5x8, en couleur dans le terminal
pentomino solve -w 8 -s numba-bitmask-prune -n 3

# toutes les solutions d'une carte
pentomino solve --card cards/exemples.txt --name "Exemple 2" -n 0

# comparer tous les solveurs disponibles en énumérant toutes les solutions du 5x7
pentomino bench -w 7 --count

# comparer seulement deux solveurs, première solution
pentomino bench -w 10 -s rust-bitmask-prune,numba-bitmask-prune --first

# nombre de solutions de chaque carte d'un fichier
pentomino cards cards/exemples.txt

# enregistrer le chemin de résolution de dlx (pour l'analyser ou le rejouer)
pentomino trace -w 6 -s dlx -n 1 -o trace.json

# 5 cartes de niveau 7 (7 pièces à placer), reproductibles, ajoutées à un fichier
pentomino generate -l 7 -c 5 --seed 42 -o cards/niveau7.txt --append

# interface web sur un autre port, sans ouvrir le navigateur
pentomino ui --port 8080 --no-browser
```

## Détail des options

`solve`
:   `-s/--solver` (défaut `numba-bitmask-prune`), `-n/--limit` (nombre de solutions, `0` = toutes, défaut 1),
    `--max-nodes` (plafond d'effort, dans l'unité du solveur), `--color/--no-color`.

`bench`
:   `-s/--solvers a,b,c` (défaut : tous les disponibles), `--count` (toutes les solutions) ou `--first`
    (première solution, défaut), `--max-nodes` (défaut 20 000 000). Chaque solveur est « chauffé » avant la
    mesure (compilation JIT de Numba).

`cards`
:   `fichier.txt` (obligatoire), `-s/--solver` (défaut `numba-bitmask-prune`). Énumère toutes les solutions de
    chaque carte et affiche leur nombre, la largeur, les pièces pré-posées et à placer, et le temps.

`trace`
:   `-s/--solver` (défaut `bitmask-prune` ; seulement les solveurs avec trace : `naive`, `bitmask`,
    `bitmask-prune`, `bitmask-mrv`, `dlx`), `-n/--limit`, `--max-nodes`,
    `--max-events` (défaut 1 000 000), `-o/--output` fichier JSON (voir [Format de la trace](../reference/trace.md)).

`generate`
:   `-l/--level` (3 à 10, obligatoire), `-w/--width`, `-c/--count`, `--seed`, `--free-pool`,
    `--allow-multiple`, `--max-attempts` (défaut 200), `-o/--output`, `--append`.
    Voir [Générateur de cartes](generateur.md).

`ui`
:   `--host` (défaut `127.0.0.1`), `--port` (défaut 8000), `--cards-dir` (défaut `cards`),
    `--browser/--no-browser`.

## Sortie de `bench`

Exemple (sans la ligne de titre) avec `pentomino bench -w 7 --count -s bitmask,bitmask-prune,dlx,rust-bitmask-prune,asp,cpsat` :

```text
solveur               solutions       effort unité                 temps (s)  complet
bitmask                    5584       194603 placements essayés        0.344  oui
bitmask-prune              5584       150052 placements essayés        0.300  oui
dlx                        5584        90189 placements essayés        5.071  oui
rust-bitmask-prune         5584       150052 placements essayés        0.006  oui
asp                        5584        68078 choix                     0.933  oui
cpsat                      5584       184396 branches                  1.104  oui

Les efforts ne se comparent qu'entre solveurs de même unité ; les temps, entre tous.
```

L'**effort** et le nombre de solutions ne dépendent pas de la machine, contrairement au temps. L'effort est compté
dans l'unité que déclare chaque solveur ; `bench` regroupe les solveurs par unité, et `pentomino solvers` affiche
celle de chacun (voir [Mesurer l'effort](../algorithmes/index.md#mesurer-leffort)). Les temps de tous les
solveurs sont dans [Performances](../algorithmes/performances.md).
