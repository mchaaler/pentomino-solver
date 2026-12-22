# Ajouter un solveur

Un solveur est une classe Python enregistrée dans un registre. Dès qu'il est enregistré, il apparaît
partout : `pentomino solvers`, `solve`, `bench`, l'interface web et les tests différentiels.

## 1. Écrire la classe

Créez `src/pentomino_solver/solvers/mon_solveur.py` :

```python
"""Mon solveur : backtracking sur masques, pièces les plus grosses d'abord."""

from __future__ import annotations

from time import perf_counter

from ..compiled import compile_problem
from ..problem import Problem
from .base import SolveResult, Solver, register


@register
class MonSolveur(Solver):
    name = "mon-solveur"                     # identifiant (CLI, API, interface)
    description = "Ce que fait mon solveur"  # texte affiché à l'utilisateur
    kind = "python"                          # python | numba | rust | clingo | ...
    supports_trace = True                    # sait enregistrer son chemin (voir § 3)
    effort_unit = "placements"               # unité de nodes et max_nodes (défaut)

    def solve(self, problem: Problem, limit=1, keep=1, max_nodes=None,
              trace=None) -> SolveResult:
        self._check_trace(trace)             # refuse une trace si non prise en charge
        cp = compile_problem(problem)        # placements précalculés (facultatif)
        t0 = perf_counter()
        count = nodes = 0
        stop = False
        saved = []                           # solutions gardées : tuples d'index
        # ... la recherche ...
        return SolveResult(
            self.name, count, [cp.to_solution(s) for s in saved], nodes,
            perf_counter() - t0, exhausted=not stop,
        )
```

Puis importez le module dans `src/pentomino_solver/solvers/__init__.py` pour qu'il s'enregistre :

```python
from . import mon_solveur  # noqa: F401
```

## 2. Respecter le contrat de `solve`

| Paramètre / champ | Règle |
|---|---|
| `limit` | s'arrêter après ce nombre de solutions ; `None` = toutes |
| `keep` | ne garder que les `keep` premières solutions dans `solutions` |
| `max_nodes` | plafond d'effort, **dans l'unité déclarée par le solveur** : ne jamais dépasser `max_nodes` ; si on s'arrête à cause du plafond, `exhausted=False`. Seule exception : `cpsat`, dont le moteur ne sait pas limiter ses branches ([écart documenté](algorithmes/cpsat.md#effort-limit-keep-et-max_nodes)) |
| `count` | nombre de solutions trouvées ; exact si `exhausted` |
| `nodes` | effort de la recherche, **dans l'unité déclarée par le solveur** (`effort_unit`) ; il n'est comparé qu'entre solveurs de même unité |
| `exhausted` | `True` seulement si **tout** l'espace de recherche a été exploré |
| `solutions` | tuples de `Placement` **incluant les pièces pré-posées**, triés par nom de pièce (`cp.to_solution` le fait) |

Quelques points à connaître :

- **L'unité d'effort** (`effort_unit`) est l'une des clés de `EFFORT_UNITS` (`solvers/base.py`) :
  `"placements"` (placements essayés, la valeur par défaut, pour tout backtracking qui pose des placements),
  `"branches"` ou `"choices"` pour un solveur déclaratif qui compte ses décisions à sa façon. Un solveur
  qui pose des placements garde `"placements"` : son effort se compare alors à celui de tous les
  autres. Pour une unité nouvelle, ajoutez-la à `EFFORT_UNITS` avec son libellé. Le générateur de
  cartes n'accepte qu'un solveur en placements (voir [L'effort indiqué](utilisation/generateur.md#leffort-indique)).

- **Une solution ne doit être comptée qu'une fois.** Remplir toujours la première case vide (ou une case
  choisie de façon déterministe, comme DLX et `bitmask-mrv`) en essayant **tous** les placements qui la
  couvrent garantit qu'on ne trouve pas deux fois le même pavage dans un autre ordre (voir
  [Chaque solution n'est comptée qu'une fois](algorithmes/mrv.md#chaque-solution-nest-comptee-quune-fois)).
- **Les pièces pré-posées** sont déjà dans `cp.init_occ` (cases) et `cp.init_used` (pièces) ;
  `cp.placements` ne contient que les placements compatibles avec elles.
- **La réserve** : `problem.pool` donne les pièces utilisables ; `cp.pids[i]` est la pièce du placement `i`.
- Un **backend compilé** (Numba, Rust, C…) reçoit les tableaux de `compile_problem` : `masks` (uint64),
  `pids` (int32), `offsets` (CSR), `full`, `init_occ`, `init_used`, `not_row0`, `not_row4`.
  Pour Numba et Rust, héritez de `NumbaSolver` (`nb_base.py`) ou de `RustSolver` (`rs_base.py`) : il ne reste que
  l'appel du noyau à écrire.
  Si le backend dépend d'un paquet optionnel, redéfinissez `available()` pour renvoyer `(False, "raison")`
  quand il manque : le solveur apparaîtra « indisponible » au lieu de faire échouer l'import.
  Déclarez le paquet dans un groupe de dépendances uv (comme `rust`, `asp` et `cpsat`), et livrez les fichiers
  annexes (un programme `.lp` pour `asp`) dans le dossier du paquet : ils sont inclus dans la roue et se
  lisent avec `importlib.resources`.

## 3. Enregistrer le chemin de résolution (facultatif)

Pour que l'interface puisse rejouer la recherche, mettez `supports_trace = True` et appelez l'enregistreur
`trace` (s'il n'est pas `None`) aux bons moments. `i` est l'**index du placement** dans
`compile_problem(problem).placements`.

| Appel | Quand |
|---|---|
| `trace.place(i)` | juste après avoir posé le placement `i` (une fois par nœud compté) |
| `trace.remove(i)` | quand on le retire ; toujours le dernier posé (pile) |
| `trace.prune(case)` | quand on abandonne la branche courante pour une raison détectée ; `case` = une case vide qui la justifie |
| `trace.solution()` | quand les placements posés forment une solution |

```python
nodes += 1
if trace is not None:
    trace.place(i)
...
if trace is not None:
    trace.remove(i)
```

Les tests vérifient automatiquement, pour chaque solveur traçable, que le nombre de `place` est égal à
`nodes`, que chaque pose est suivie de son retrait, et que **rejouer la trace redonne exactement les
solutions renvoyées**. Si votre solveur construit ses propres placements (comme `naive`), retrouvez leur
index avec un dictionnaire `{placement: index}` construit sur `compile_problem(problem).placements`.

## 4. Tester

Les tests existants prennent automatiquement en compte les nouveaux solveurs enregistrés :

```bash
uv run pytest            # tests rapides : mêmes nombres pour tous les solveurs
uv run pytest -m slow    # 5×12 complet : 4 040 solutions (avec numba-bitmask-prune)
uv run pentomino bench -w 7 --count -s bitmask,mon-solveur
```

- `tests/test_pentomino.py` : solutions valides, **même nombre de solutions que les autres solveurs**
  (plateaux 5 × 3, 5 × 4 et cartes d'exemple), respect de la réserve.
- `tests/test_trace.py` : cohérence de la trace (si `supports_trace`).

## 5. Le faire apparaître dans la documentation

Ajoutez une page dans `docs/algorithmes/` et une entrée dans le tableau de
[la vue d'ensemble](algorithmes/index.md) et dans `nav` de `zensical.toml`.

Toutes les pages d'algorithmes ont la même structure :

1. **L'idée** : un ou deux paragraphes, sans code : ce que fait le solveur, ce qui le distingue des autres ;
2. un corps libre, avec des titres propres au sujet, et les [notations communes](algorithmes/index.md#notations) ;
3. **En pratique** : ce que ça donne, en quelques phrases ;
4. **Limites**, s'il y en a ;
5. la ligne **Source**, vers le fichier du solveur.

`docs/scripts/bench.py` mesure tous les solveurs enregistrés : relancez-le, régénérez les figures et complétez
[Performances](algorithmes/performances.md). Les tableaux de temps ne figurent que dans cette page : celle du
solveur explique son idée et y renvoie.
