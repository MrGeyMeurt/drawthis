# drawthis

Plugin Claude Code qui génère des schémas au style dessiné à la main : workflow, architecture, 
cycle de vie, infra, séquence, matrice actuel → cible, structure. Chaque schéma tient en un seul PNG, que 
tu peux rouvrir sur [excalidraw.com](https://excalidraw.com) pour le retoucher et que Claude peut mettre à jour. Le dossier 
[`examples/`](examples/) contient le script d'un exemple par type de schéma.

![Utiliser drawthis : demande, préparation par Claude, validation, schéma PNG, puis retouche ou mise à jour](docs/diagrams/drawthis-deroule.png)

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

Par défaut, Claude Code ne met pas à jour tout seul les plugins qui ne viennent pas d'Anthropic. Pour
l'activer : `/plugin`, onglet **Marketplaces**, `drawthis`, puis **Enable auto-update**. Pour une mise à
jour à la main :

```
/plugin marketplace update drawthis
/reload-plugins
```

## Utilisation

Demande-le simplement à Claude : « dessine l'archi de ce projet », « quels schémas seraient utiles
ici, pour moi ou pour les partager ? », « planifions la feature X avec un workflow », « mets à jour
le schéma stockage : ajoute le NAS », « en classique », « en anglais », « pour une diapo »,
« aux couleurs du projet », ou tape `/drawthis`.

Les textes du schéma suivent la langue des documents du projet (français s'il n'y en a pas). « En anglais »
ou « en français » dans ta demande l'emporte toujours.

Le PNG arrive dans `docs/diagrams/<nom>.png`. Il contient sa scène et sa source : tu peux l'ouvrir 
et le modifier sur [excalidraw.com](https://excalidraw.com), demander à Claude de le mettre à jour, 
ou le partager tel quel. Un outil de compression d'images supprime ces données. Si tu veux un PNG 
sans elles, demande-le « sans données intégrées ».

## Dépannage

- **« aucun navigateur … trouvé »** : indique le chemin avec `--browser`, ou retiens-le avec la
  variable `DRAWTHIS_BROWSER`.
- **« bibliothèque Excalidraw non chargée »** : pas d'accès à esm.sh. Si le sandbox de Claude Code
  bloque le réseau, autorise-le pour cette commande.
- **« serveur local impossible »** : le sandbox de Claude Code (macOS, Linux) empêche le rendu
  de lancer son serveur local, et Chrome ne peut pas y tourner non plus. Claude relance donc
  la commande hors sandbox et te demande l'autorisation : accepte. Pour ne plus avoir à le faire,
  ajoute `"Bash(python3 */drawthis/scripts/render.py *)"` à permissions.allow dans `~/.claude/settings.json`.
  La description d'un schéma est du texte, jamais exécuté. Mais avec cette règle, un générateur Python (anciens
  schémas, placement à la main), écrit par Claude, s'exécutera hors sandbox sans que tu l'aies relu.
- **Le navigateur ne répond pas** : `render.py` réessaie tout seul avec `--no-sandbox` (le sandbox
  de Chrome peut entrer en conflit avec celui de Claude Code).

## Contribuer

Voir [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Licence

MIT, voir [`LICENSE`](LICENSE).
