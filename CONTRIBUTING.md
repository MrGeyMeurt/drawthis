# Contribuer à drawthis

## Développer en local

Ajoute la marketplace depuis ton clone : `/plugin marketplace add ~/chemin/vers/drawthis`, puis
`/plugin install drawthis@drawthis`. Tes modifications s'appliquent avec `/reload-plugins`, sans
push.

Une marketplace locale fait lire le plugin directement dans ton clone. Changer de branche change
donc ce que Claude charge, et déplacer ou supprimer le clone casse le plugin. Pour revenir à la
version publiée : `/plugin marketplace remove drawthis`, puis les deux commandes du README.

## Publier une version

Les utilisateurs ne reçoivent une mise à jour que si `version` change dans
`.claude-plugin/plugin.json`. À chaque release : incrémenter `version` (semver), fusionner, puis
taguer `vX.Y.Z` et créer la release GitHub.

## Compatibilité du kit

Chaque PNG embarque son générateur, mais pas `kit.py` : à la mise à jour d'un schéma, ce générateur
tourne avec le kit de la version installée. Ne jamais retirer ni renommer un paramètre ou une
fonction du kit, seulement en ajouter. Un changement de rendu s'applique aussi aux anciens schémas
dès qu'ils sont re-rendus.

## Tests

`python -m unittest discover tests` : `--check` et placement du kit, sans navigateur ni Internet.

## Arborescence

```
.claude-plugin/      plugin.json, marketplace.json
SKILL.md             déroulé suivi par Claude
references/          charte visuelle, API du kit
examples/            un générateur par type de schéma
tests/               tests de `--check` et du placement
scripts/
├── kit.py           fonctions de dessin (bibliothèque standard)
├── render.py        validation + rendu avec le navigateur installé
└── metrics.json     largeurs estimées des polices (remplacées par des mesures au 1er rendu)
```

## Rendu

`render.py` lance le navigateur sans interface, lui sert la page de rendu depuis `127.0.0.1` et
récupère le PNG. Cache (mesures des polices, profil du navigateur) : `~/Library/Caches/drawthis`
(Mac), `%LOCALAPPDATA%\drawthis` (Windows), `~/.cache/drawthis` (Linux).

| Commande | Effet |
|---|---|
| `render.py x.gen.py --check` | génère et valide, sans navigateur |
| `render.py x.gen.py --out docs/diagrams/x.png` | génère, valide, rend |
| `render.py docs/diagrams/x.png --extract` | ressort le générateur intégré au PNG |
| `render.py docs/diagrams/x.png` | re-rend le PNG depuis son générateur intégré |
| options | `--style classique`, `--no-embed`, `--browser CHEMIN`, `--scale N`, `--keep-scene` |
