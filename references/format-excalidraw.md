# Format Excalidraw : ce qu'il faut savoir

Pour les cas que la description texte de `SKILL.md` ne couvre pas (placement à la main), et pour les
anciens schémas. On ne rédige **pas** le JSON à la main : on écrit un petit générateur Python qui utilise
`scripts/kit.py` (voir `examples/*.gen.py`) et on le passe à `render.py`, qui le lance avec le kit
dans son chemin d'import. Ce fichier explique ce que le kit fait à ta place, pour
corriger un fichier existant ou comprendre un avertissement de `render.py --check`.

## API du kit (résumé)

```python
from kit import Diagram
d = Diagram("Titre", lang="fr"|"en", style="croquis", subtitle=None, date=None,   # cartouche placé à save() : titre centré + sous-titre, date en pied ; header=False pour l'omettre
            support=None,                            # "diapo" | "a4" | "readme" : taille du texte affiché vérifiée
            palette=None)                            # charte d'un projet : {"bleu": "#3b5bdb"}, voir charte.md
n = d.block(titre, sous_titre, couleur, cx, cy, shape="rect"|"ellipse"|"diamond"|"cylinder",
            dashed=False, w=None, h=None)           # placé par son CENTRE, taille calculée
Diagram.size_for(titre, sous_titre, shape)           # (w, h) avant placement, pour aligner
d.container(nom, [blocs ou cadres], pad=30, mono=False, label_pos="top-left")   # cadre pointillé autour des blocs (+ badges) ; nom : top|bottom-left|right ; color=, fill=, label_color= : bord, fond, nom
d.badge(bloc, texte, couleur)                        # statut sous un bloc
d.note(texte, x, y) ; d.leader((x1, y1), (x2, y2))   # post-it + ligne de rappel
d.point(bloc, "bottom-right")                         # point du bord (coin ou côté), pour leader ou arrow
d.num(cx, cy, n) ; d.start(cx, cy) ; d.end(cx, cy)
d.arrow(a, b, sides=("right", "left"), via=[(x, y)], color="noir", dashed=False,
        label="oui", label_at=(x, y))               # a, b : blocs, cadres ou points
d.text(s, x, y, taille, couleur, align="center"|"left", mono=False)   # x = centre si center
# structure
z = d.zone(titre, couleur, ["feuille", ("feuille haute", 100), "…"], cx, haut, w=None)   # empiler : haut = z.bottom + 18
# séquence
d.actor(nom, cx, sub=) ; ps = d.participants([...], x0=, gap=, colors=[...])
d.lifelines([...], y_bas) ; d.message(a, b, y, libellé, reply=False, dx=0)
d.activation(p, y1, y2) ; d.frame("loop", "condition", premier, dernier, y1, y2) ; d.separator(x, y, w, cond)
d.legend([("bleu", "étape"), ("ligne", "bleu", True, "boucle")])   # centrée sous le contenu
d.save()                                             # obligatoire, à la fin : render.py récupère la scène
```

Les nœuds exposent `x, y, w, h, cx, cy, left, right, top, bottom` pour placer la suite.

## Ce que le kit garantit

- **Mesure avant placement** : la taille des blocs vient des largeurs réelles des polices
  (`scripts/metrics.json`). Rien n'est agrandi après coup, donc les flèches tombent juste.
- **Textes libres groupés avec leur forme** : une forme Excalidraw ne porte qu'un seul texte lié
  (une seule taille, une seule couleur). Titre 20 noir + sous-titre 16 gris imposent deux textes
  libres, partageant le `groupIds` de la forme pour qu'on déplace le bloc d'un seul tenant.
- **Couleur du texte forcée** (un texte lié prendrait la couleur du trait de sa forme).
- **Coudes dessinés point par point** (`elbowed` n'est pas fiable) et **flèches calculées de bord à
  bord** avec 8 px d'écart : les liaisons (`startBinding` / `endBinding`) ne raccourcissent rien.
- **Textes centrés recentrés au rendu** : `render.py` remesure chaque texte avec la vraie police
  et garde son centre, ce qui rend le passage croquis ↔ classique sans casse.

## Pourquoi pas les « skeletons » Excalidraw

Testé (`convertToExcalidrawElements`, v0.18.0) : un seul `label` par forme, couleur du label imposée
par le trait, `elbowed` ignoré, flèches non raccourcies, textes décalés d'une demi-largeur. Plus de
corrections que de gain : on garde les éléments complets produits par le kit.

## Corriger un fichier à la main

- Champs d'un texte : `text` et `originalText` identiques, `fontSize`, `fontFamily: 5`
  (`3` = chasse fixe, gardée par `render.py` quel que soit le style),
  `textAlign`, `lineHeight: 1.25`, `containerId: null`.
- Flèche : `x, y` = premier point absolu, `points` relatifs, `startBinding` / `endBinding`
  `{elementId, focus: 0, gap: 8}`, et la flèche listée dans `boundElements` des formes reliées.
- `id` uniques ; `seed` différent par élément.
- Après toute retouche : `render.py --check`, puis rendu.
- `render.py x.gen.py --keep-scene` écrit aussi la scène en `.excalidraw` (débogage).
