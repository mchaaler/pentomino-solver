# Interface web

```bash
uv run pentomino ui
```

La page s'ouvre dans le navigateur. Elle est faite de trois zones :

- **à gauche**, d'où vient le problème : *Libre*, *Cartes*, *Éditeur*, *Générer* ;
- **au centre**, le plateau et le lecteur du chemin de résolution ;
- **à droite**, le solveur (*Résoudre*) et le banc d'essai (*Comparer*).

![Lecture d'une trace : un élagage est en cours](../assets/ui/trace.png)

## Choisir un problème

**Libre**
:   Choisissez une largeur (1 à 12) et cochez les pièces de la réserve (**Toutes** / **Aucune** pour
    aller vite ; toutes cochées = choix libre parmi les 12), puis cliquez sur **Charger ce problème**.
    La réserve doit contenir au moins autant de pièces que de colonnes.

**Cartes**
:   Les fichiers `.txt` du dossier `cards/` (ou de `--cards-dir`), avec leurs cartes. Cliquez sur une
    carte pour la charger. **Actualiser** relit le dossier, par exemple après avoir modifié un fichier à la
    main ; un fichier mal formé est signalé avec son erreur, sans empêcher la lecture des autres.

**Éditeur**
:   Posez des pièces à la main pour créer une carte. L'éditeur reprend le problème courant : on peut
    donc partir d'une carte chargée ou générée.

    - cliquez sur une pièce de la palette, puis sur le plateau (la pièce est centrée sur la case visée ;
      l'aperçu est rouge si la pièce déborde ou chevauche) ;
    - <kbd>R</kbd> ou **Tourner** tourne la pièce, <kbd>F</kbd> ou **Retourner** la retourne ;
    - cliquez sur une pièce du plateau pour la retirer ; **Vider** retire toutes les pièces et remet la
      réserve sur « libre » ;
    - changer la largeur retire les pièces qui ne tiennent plus dans le plateau ;
    - choisissez la réserve (libre, ou pièces choisies), le nom de la carte et le fichier, puis
      **Enregistrer la carte** : elle est ajoutée à la fin de ce fichier dans `cards/`. Le texte de la
      carte s'affiche en dessous.

    ![L'éditeur de cartes](../assets/ui/editor.png)

**Générer**
:   Réglages : le niveau (nombre de pièces à placer, 3 à 10) ; la largeur (« au hasard » ou imposée) ;
    le nombre de cartes (1 à 20) ; la graine (vide = au hasard, sinon les mêmes cartes à chaque fois) ;
    **réserve libre** (toutes les pièces non pré-posées sont permises, plus difficile) ; **accepter
    plusieurs solutions** (sinon, seules les cartes à solution unique sont gardées).

    **Générer** affiche la liste des cartes avec leur nombre de solutions et leur effort, et charge la
    première ; cliquez sur une autre pour la charger. **Enregistrer toutes** ajoute les cartes au
    fichier indiqué dans `cards/`. Voir [Générateur de cartes](generateur.md).

Les pièces **pré-posées** sont hachurées et leur lettre est en minuscule.

## Résoudre

| Réglage | Effet |
|---|---|
| Solveur | les solveurs marqués *(avec trace)* savent enregistrer leur chemin de résolution ; ceux marqués *(sans trace)* (Numba, Rust, `memo`, `asp`, `cpsat`) donnent seulement les solutions |
| Nombre de solutions | `1` pour s'arrêter à la première, `0` pour toutes |
| Plafond d'effort | limite l'effort, dans l'unité du solveur affichée à côté (2 millions par défaut pour les solveurs Python, aucun pour Numba, Rust, `asp` et `cpsat`) ; pour `cpsat`, le plafond est [approché](../algorithmes/cpsat.md#effort-limit-keep-et-max_nodes) |
| Enregistrer le chemin | active la trace (solveurs Python marqués *(avec trace)*) |
| Plafond d'événements | taille maximale de la trace (1 million par défaut) ; au-delà, elle est **tronquée** mais le résultat reste exact |

Le panneau de résultats donne le nombre de solutions, l'effort avec son unité (placements essayés, choix
ou branches), le temps et l'état de la recherche : *complète*, *arrêt après N solution(s)*, ou
*plafond d'effort atteint* (le nombre de solutions est alors un minimum). Les boutons **n° 1, n° 2…** affichent chaque solution trouvée (200 au plus).

## Lire le chemin de résolution

Avec un solveur traçable, le lecteur apparaît sous le plateau.

| Commande | Effet |
|---|---|
| ▶ / ⏸ (ou <kbd>Espace</kbd>) | lecture / pause ; la lecture s'arrête sur chaque solution |
| ◀︎ et ▶︎\| (ou <kbd>←</kbd> <kbd>→</kbd>) | un événement en arrière / en avant |
| ⏮ ⏭ | début / fin de la trace |
| ◀ sol. / sol. ▶ | solution précédente / suivante |
| barre de progression | aller directement à n'importe quel moment |
| Vitesse | de 1 à 100 000 événements par seconde |

À chaque instant :

- la **dernière pièce posée** est entourée de blanc ;
- un **élagage** colore en rouge, avec une croix, la région vide qui rend la branche impossible
  (voir [Masques de bits et élagage](../algorithmes/bitmask.md)) ;
- une **solution** encadre le plateau en vert ;
- les compteurs donnent la profondeur (pièces posées) et le nombre de poses, retraits, élagages et solutions
  depuis le début.

## Comparer les solveurs

L'onglet **Comparer** lance tous les solveurs disponibles sur le problème courant, première solution ou
toutes, avec le même plafond (dans l'unité de chaque solveur). Les lignes sont regroupées par unité
d'effort : un effort ne se compare qu'au sein de son bloc, les temps entre tous. L'étoile marque le plus
rapide.

![Comparaison des solveurs sur une carte générée](../assets/ui/compare.png)

!!! note "Recherches longues"
    Il n'y a pas de bouton d'annulation : pour un gros problème avec un solveur Python, gardez un plafond
    d'effort. Énumérer tout le 5 × 12 prend une minute et demie avec `naive`, plus de 6 minutes avec `dlx`.
