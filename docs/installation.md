# Installation

L'application est un paquet Python géré avec [uv](https://docs.astral.sh/uv/). Le backend Rust,
clingo et OR-Tools sont **optionnels** : sans eux, les solveurs `rust-*`, `asp` ou `cpsat` sont
simplement marqués « indisponible ».

| Composant | Indispensable ? | Rôle |
|---|---|---|
| uv | oui | installe Python 3.13+ et les dépendances |
| Rust (rustup) + outils de compilation | non | construisent l'extension `pentomino_rs` (groupe `rust`) |
| clingo (paquet Python, groupe `asp`) | non | résout le programme logique du solveur `asp` |
| OR-Tools (paquet Python, groupe `cpsat`) | non | résout le modèle de contraintes du solveur `cpsat` |
| Zensical (via `uvx`) | non | construit cette documentation |

=== "Windows 11 (natif)"

    **1. uv**

    ```powershell
    winget install astral-sh.uv
    ```

    **2. Récupérer le projet et installer les dépendances**

    ```powershell
    cd pentomino-solver
    uv sync
    uv run pytest          # tous les tests doivent passer
    ```

    **3. (Optionnel) Rust**

    Rust sous Windows a besoin des outils de compilation MSVC :

    ```powershell
    winget install Microsoft.VisualStudio.2022.BuildTools --override "--quiet --wait --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
    winget install Rustlang.Rustup
    ```

    **Fermez puis rouvrez tous les terminaux** (et l'IDE s'il contient le terminal) : rustup ajoute
    `%USERPROFILE%\.cargo\bin` au `PATH`, mais un programme déjà lancé ne voit pas ce changement.
    Vérifiez avec `cargo --version`.

=== "Linux / WSL2"

    **1. uv et outils de compilation**

    ```bash
    curl -LsSf https://astral.sh/uv/install.sh | sh
    sudo apt update && sudo apt install build-essential pkg-config
    ```

    **2. Récupérer le projet**

    Sous WSL, travaillez dans votre dossier Linux (`~/`), pas dans `/mnt/c` ou `/mnt/d` :
    c'est beaucoup plus rapide, et un `uv sync` y créerait un `.venv` Linux à la place de celui de Windows.

    ```bash
    git clone "/mnt/d/chemin/vers/pentomino-solver" ~/pentomino-solver
    cd ~/pentomino-solver
    uv sync
    uv run pytest
    ```

    **3. (Optionnel) Rust**

    ```bash
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
    source ~/.cargo/env
    ```

## Construire le backend Rust

L'extension `pentomino_rs` est déclarée dans `pyproject.toml` comme un groupe de dépendances optionnel,
`rust`, dont la source est le dossier `rust/`. uv la construit avec maturin (en mode release) et
l'inscrit dans `uv.lock` :

```bash
uv sync --group rust
uv run pentomino solvers    # les solveurs rust-* doivent être « ok »
```

| Situation | Ce qui se passe |
|---|---|
| `uv sync` sans `--group rust` | l'extension est **retirée** : `uv sync` installe exactement les groupes demandés |
| `uv run …` | l'extension reste : `uv run` complète l'environnement sans rien retirer |
| code Rust modifié (`rust/src/*.rs`, `Cargo.toml`) | `uv sync --group rust` reconstruit ; sans lui, l'ancienne version reste |
| rien de modifié | `uv sync --group rust` réutilise l'extension déjà construite (aucune compilation) |
| pas de `cargo` dans le `PATH` | maturin télécharge une chaîne Rust temporaire (≈ 1 min la première fois) |

!!! tip "Toujours `--group rust` avec `uv sync`"
    Si vous oubliez l'option, relancez simplement `uv sync --group rust` : la réinstallation est immédiate tant
    que le code Rust n'a pas changé.

!!! note "Chaîne Rust téléchargée par maturin"
    Sans `cargo`, maturin installe lui-même une chaîne Rust temporaire. Sous Windows, il faut quand
    même les outils de compilation MSVC (l'éditeur de liens) : installer rustup comme ci-dessus reste
    le plus simple, et les reconstructions sont plus rapides.

## Installer clingo et OR-Tools (solveurs `asp` et `cpsat`)

Le solveur [`asp`](algorithmes/asp.md) délègue la recherche à [clingo](https://potassco.org/clingo/),
déclaré comme le groupe de dépendances optionnel `asp`. Le paquet `clingo` publie des roues
précompilées (Windows, Linux, macOS) : rien à compiler.

Le solveur [`cpsat`](algorithmes/cpsat.md) fait de même avec CP-SAT, le solveur de contraintes
d'[OR-Tools](https://developers.google.com/optimization) : groupe optionnel `cpsat`, paquet `ortools`, lui aussi en
roues précompilées. Il installe aussi ses propres dépendances, dont pandas et protobuf.

`uv sync` installe **exactement** les groupes demandés : chaque groupe absent de la commande est retiré.
Pour garder le backend Rust avec clingo ou OR-Tools, nommez tous les groupes voulus :

```bash
uv sync --group rust --group asp --group cpsat   # Rust, clingo et OR-Tools
uv sync --group rust --group cpsat               # Rust et OR-Tools (retire clingo)
uv sync --group cpsat                            # OR-Tools seul (retire les autres)
uv run pentomino solvers                         # doivent être « ok »
```

Le programme logique d'`asp` (`src/pentomino_solver/solvers/pentomino.lp`) fait partie du paquet : le solveur fonctionne
aussi hors du dépôt source, depuis une roue installée.

## Lancer l'application

```bash
uv run pentomino ui         # ouvre le navigateur sur http://127.0.0.1:8000
uv run pentomino --help     # toutes les commandes
```

L'application tourne **en local** : le serveur n'écoute que sur `127.0.0.1`. Options utiles de
`pentomino ui` : `--port 8080`, `--no-browser`, `--cards-dir mon-dossier`.

## Construire cette documentation

Zensical est lancé par `uvx`, dans un environnement à part : il ne touche pas au `.venv` du projet.

```bash
uvx zensical serve            # aperçu sur http://localhost:8000
uvx zensical build --clean    # site statique dans site/
```

!!! warning "Même port que l'interface"
    `zensical serve` et `pentomino ui` utilisent tous deux le port 8000 : le second lancé échoue.
    Pour avoir les deux en même temps, déplacez l'un d'eux, par exemple
    `uvx zensical serve -a localhost:8001` ou `pentomino ui --port 8080`.

L'aperçu se met à jour tout seul à chaque enregistrement d'un fichier de `docs/`. Si la page ne bouge
plus (son onglet affiche « Waiting for connection »), rechargez-la une fois : elle a perdu le contact
avec le serveur, par exemple après un redémarrage de celui-ci.

Les illustrations sont générées à partir du code :

```bash
uv run python docs/scripts/bench.py     # mesures (≈ 15 min) → docs/data/bench.json
uv run python docs/scripts/figures.py   # figures SVG → docs/assets/figures/
```

Le workflow `.github/workflows/docs.yml` publie la documentation sur GitHub Pages à chaque push
sur `main`, une fois le dépôt hébergé sur GitHub (réglage *Settings › Pages › Source : GitHub Actions*).
