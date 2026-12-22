# Format des cartes

Un fichier de cartes est un fichier texte UTF-8 ; les cartes y sont séparées par une ligne `---`.

```text
# niveau 6 (6 pièces à placer), plateau 5x10, réserve exacte
name: Ma carte
use: LNPVYZ
. . . . F W W . . .
. . . F F F W W . .
. . . . U F U W . .
. . . . U U U . . .
I I I I I . . . . .
---
name: Plateau libre 5x7
. . . . . . .
. . . . . . .
. . . . . . .
. . . . . . .
. . . . . . .
```

| Élément | Règle |
|---|---|
| `# …` | commentaire, jusqu'à la fin de la ligne (le générateur y note niveau, graine, effort) |
| `name: …` | nom de la carte (facultatif ; défaut « carte N ») ; pas de `#` dans le nom |
| `use: …` | facultatif : les pièces de la réserve pour compléter ; absent = toutes les pièces qui ne sont pas pré-posées |
| 5 lignes de grille | `.` (ou `_`) = case vide, une lettre = case d'une pièce pré-posée ; espaces facultatifs |

La largeur du plateau est la longueur des lignes. Les cinq cases d'une même lettre doivent former
**ce pentomino-là** (dans n'importe quelle orientation), sinon le fichier est refusé avec un message.
Une même lettre ne peut apparaître qu'une fois.

En Python :

```python
from pentomino_solver import load_cards, parse_card
from pentomino_solver.generator import format_card

cards = load_cards("cards/exemples.txt")      # list[Card(name, problem)]
texte = format_card(cards[0], ["un commentaire"])
```
