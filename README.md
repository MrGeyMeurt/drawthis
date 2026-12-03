# drawthis

![Déroulé d'un schéma drawthis](docs/diagrams/drawthis-deroule.png)

Plugin Claude Code : générateur de schémas .png au rendu dessiné à la main (workflow, architecture,
cycle de vie, infra, séquence, matrice actuel → cible). Chaque schéma tient en **un seul PNG** : on
peut le rouvrir sur [excalidraw.com](https://excalidraw.com) pour le retoucher, et Claude peut le mettre à jour. Un exemple par
type de schéma dans [`examples/`](examples/).

## Prérequis

Normalement déjà présents :
- **Python 3**
- **un navigateur Chrome, Edge, Chromium ou Brave**, pas Safari ni Firefox (sous Windows, Edge
  est déjà installé)
- **Internet au moment du rendu** (la bibliothèque Excalidraw est chargée depuis esm.sh)

## Installation

Dans Claude Code :

```
/plugin marketplace add MrGeyMeurt/drawthis
/plugin install drawthis@drawthis
```

Le plugin est installé pour ton utilisateur : il est disponible dans tous tes projets.

## Utilisation

Demande-le simplement à Claude : « dessine l'archi de ce projet », « quels schémas seraient utiles
ici, pour moi ou pour les partager ? », « planifions la feature X avec un workflow », « mets à jour
le schéma stockage : ajoute le NAS », « en classique », « en anglais », ou tape `/drawthis`.

Le PNG arrive dans `docs/diagrams/<nom>.png`. Il embarque sa scène et son script : on peut le
rouvrir sur excalidraw.com, Claude peut le mettre à jour, et il se partage tel quel (il ne contient
rien de plus que ce qui est visible). Un outil de compression d'images (ImageOptim…) efface ces
données. Pour un PNG sans données, demande-le « sans données intégrées ».

## Dépannage

- **« aucun navigateur … trouvé »** : indique le chemin avec `--browser`, ou retiens-le avec la
  variable `DRAWTHIS_BROWSER`.
- **« bibliothèque Excalidraw non chargée »** : pas d'accès à esm.sh. Si le sandbox de Claude Code
  bloque le réseau, autorise-le pour cette commande.
- **« serveur local impossible »** : le sandbox de Claude Code (macOS, Linux) bloque le petit
  serveur local du rendu (et Chrome lui-même ne peut pas y tourner). Claude relance la commande
  hors sandbox ; accepte la demande. Pour ne plus être sollicité, ajoute à `permissions.allow`
  dans `~/.claude/settings.json` : `"Bash(python3 */drawthis/scripts/render.py *)"`. Attention :
  le générateur du schéma, écrit par Claude, s'exécute alors hors sandbox sans relecture.
- **Le navigateur ne répond pas** : `render.py` réessaie tout seul avec `--no-sandbox` (le sandbox
  de Chrome peut entrer en conflit avec celui de Claude Code).

## Contribuer

Voir [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Licence

MIT, voir [`LICENSE`](LICENSE).
