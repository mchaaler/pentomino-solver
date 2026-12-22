# Noyaux compilés : Numba et Rust

## L'idée

`numba-bitmask`, `numba-bitmask-prune`, `rust-bitmask` et `rust-bitmask-prune` font **exactement** la même recherche que
`bitmask` / `bitmask-prune` (mêmes nœuds, mêmes solutions), mais en code machine. Python garde le
rôle d'API : il prépare le [format compilé](../modelisation.md#placements-precalcules) et lit le résultat.

```mermaid
flowchart LR
    P[Problem] --> C["compile_problem()<br/>masks, pids, offsets"]
    C --> PY[bitmask Python]
    C --> NB[noyau Numba]
    C --> RS[noyau Rust]
    PY & NB & RS --> R[SolveResult]
```

D'autres algorithmes sont compilés de la même façon. Cette page détaille les noyaux `bitmask` ; les autres sont décrits
avec leur algorithme :

| Algorithme | Numba | Rust | Page |
|---|---|---|---|
| `bitmask-mrv` | `numba-bitmask-mrv` | `rust-bitmask-mrv` | [Case la plus contrainte](mrv.md#compile-dlx-reprend-lavantage) |
| `dlx` | `numba-dlx` | `rust-dlx` | [DLX](dlx.md#en-pratique) |
| `memo` | `numba-memo` | `rust-memo` | [Mémoïsation](memo.md#les-versions-compilees) |

## Une boucle sans récursion

Les deux noyaux remplacent la récursion par une **pile explicite**. Un niveau de la pile correspond à
une pièce posée : il y en a donc au plus 12 (les tableaux en prévoient 14, par marge). Pour
chaque niveau `depth`, la pile garde le plateau (`occs[depth]`, l'`occ` de ce niveau), les pièces utilisées
(`useds[depth]`), la case visée (`cells[depth]`, la `cell` de ce niveau : une seule case, malgré le
pluriel du tableau) et la position dans la tranche CSR de cette case (`cur[depth]`, `end[depth]`).
Les autres noms sont ceux des [Notations](index.md#notations).

```text
tant que depth >= 0 :
    si cur[depth] == end[depth] : depth -= 1 (retour arrière) ; continuer
    i = cur[depth]++ ; m = masks[i] ; occ = occs[depth]
    si m & occ ou useds[depth] & (1 << pids[i]) : continuer
    nodes += 1
    nocc = occ | m
    si nocc == full : solution ; continuer
    si élagage et région impossible dans full & ~nocc : continuer
    cell ← première case vide de nocc après cells[depth]
    depth += 1 ; occs[depth] = nocc ; useds[depth] = useds[depth - 1] | (1 << pids[i])
    cells[depth] = cell ; cur[depth], end[depth] = tranche CSR de cell
```

Le noyau Numba (`solvers/nb_bitmask.py`) et le noyau Rust (`rust/src/lib.rs`) sont **volontairement
identiques ligne à ligne** : on compare ainsi deux compilateurs, pas deux algorithmes. Seule exception,
le comptage des bits d'une région (*popcount*) : Rust a une instruction pour cela (`count_ones()`),
alors qu'en Numba il est écrit à la main (voir ci-dessous).

## Numba

Le décorateur `@njit(cache=True)` compile la fonction Python à la première exécution (quelques secondes,
mises en cache sur disque ensuite). Les entrées sont des tableaux numpy (`uint64`, `int32`).
Le *popcount* est écrit à la main (algorithme de Kernighan).

Le type des indices compte aussi : comme Python, Numba accepte les indices négatifs (`t[-1]`) et vérifie donc le signe
de chaque indice. Avec des indices non signés (`uint32`), il n'a plus rien à vérifier : `numba-dlx`, qui passe son temps
à suivre des pointeurs, est devenu deux fois plus rapide.

## Rust (PyO3)

L'extension `pentomino_rs` est un module Python écrit en Rust avec [PyO3](https://pyo3.rs) et construit
par [maturin](https://www.maturin.rs). Elle reçoit des listes Python (`.tolist()`), ce qui évite la
dépendance au crate `numpy` : la conversion de quelques milliers d'entiers est négligeable.
Profil `release` avec `lto = true` et `codegen-units = 1`.

## En pratique

Avec élagage, les noyaux sont **plus de 40 fois plus rapides** que la version Python sur 5 × 12 (une demi-seconde au
lieu d'une vingtaine de secondes), avec un temps quasi identique entre Numba et Rust. Détails dans
[Performances](performances.md).

## Limites

- **Pas de trace** (`supports_trace = False`) : on visualise la même recherche avec `bitmask` / `bitmask-prune`, qui
  explorent le même arbre. Instrumenter les noyaux demanderait un tableau d'événements préalloué, en gardant la
  parité entre les deux.
- **Une étape de compilation** : à la première exécution pour Numba, à l'installation pour Rust, dont l'extension est
  optionnelle (voir [Installation](../installation.md#construire-le-backend-rust)).

Source : `src/pentomino_solver/solvers/nb_bitmask.py`, `src/pentomino_solver/solvers/rs_bitmask.py` et `rust/src/lib.rs` ; partie commune
à tous les noyaux dans `nb_base.py` et `rs_base.py`.
