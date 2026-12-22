# Pentomino Solver

Une application Python pour **résoudre le jeu Katamino** avec plusieurs algorithmes
interchangeables, comparer leurs performances et **voir comment ils cherchent**.

![Une solution du plateau 5×12 avec les 12 pentominos](assets/figures/solution-5x12.svg)

## Ce que fait l'application

- **Résoudre** le plateau libre (5 × 1 à 5 × 12) ou une **carte de défi** (des pièces pré-posées,
  et éventuellement une réserve imposée).
- **Comparer** dix-huit solveurs : Python pur (naïf, masques de bits, case la plus contrainte, Dancing Links,
  mémoïsation), noyaux compilés (Numba, Rust), avec élagage ou mémoïsation, et deux solveurs
  déclaratifs (Answer Set Programming avec clingo, contraintes avec CP-SAT).
- **Visualiser** le chemin de résolution pas à pas : chaque pose, chaque retrait, chaque élagage.
- **Générer** des cartes de défi d'un niveau choisi, avec une solution unique.
- **Créer** ses propres cartes dans un éditeur.

![L'interface web pendant la lecture d'une trace](assets/ui/trace.png)

## Par où commencer

| Je veux… | Page |
|---|---|
| installer l'application (Windows ou Linux) | [Installation](installation.md) |
| utiliser l'interface graphique | [Interface web](utilisation/interface.md) |
| utiliser la ligne de commande | [Ligne de commande](utilisation/cli.md) |
| comprendre comment le problème est représenté | [Règles et modélisation](modelisation.md) |
| comprendre les algorithmes | [Algorithmes](algorithmes/index.md) |
| comparer les temps de calcul | [Performances](algorithmes/performances.md) |
| créer des cartes de défi d'un niveau donné | [Générateur de cartes](utilisation/generateur.md) |
| ajouter mon propre algorithme | [Ajouter un solveur](ajouter-un-solveur.md) |
| écrire une carte, lire une trace, appeler l'API | [Référence](reference/cartes.md) |
| retrouver le sens d'un terme | [Glossaire](reference/glossaire.md) |

## En bref

```bash
uv sync                   # dépendances Python
uv sync --group rust      # optionnel : la même chose, plus le backend Rust
uv sync --group rust --group asp --group cpsat   # optionnel : tous les solveurs
uv run pentomino ui       # interface web sur http://127.0.0.1:8000
```

!!! info "Crédits"
    Ce projet a été développé avec l'aide de Claude (Anthropic), via Claude Code.
    Les cartes fournies dans `cards/exemples.txt` sont inventées : ce ne sont pas les cartes officielles du jeu.

!!! note "Projet non officiel"
    Projet personnel, sans lien avec Gigamic, l'éditeur du jeu Katamino. « Katamino » est une marque de son
    propriétaire, citée ici seulement pour désigner le jeu. Code sous licence MIT.
