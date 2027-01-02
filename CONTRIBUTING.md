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
`.claude-plugin/plugin.json`. À chaque release : incrémenter `version` (semver), refaire les schémas
du README (`render.py` sur chaque PNG de `docs/diagrams/`, avec `--sub` si le contenu a changé),
fusionner, puis taguer `vX.Y.Z` et créer la release GitHub.

## Compatibilité

Chaque PNG embarque sa source (une description texte, ou un générateur Python pour les schémas
plus anciens et ceux placés à la main), mais pas les scripts : à la mise à jour d'un schéma, elle
tourne avec la version installée. Ne jamais retirer ni renommer un rôle ou une option de la
description, un paramètre ou une fonction du kit : seulement en ajouter. Un changement de rendu ou de
placement s'applique aussi aux anciens schémas dès qu'ils sont re-rendus.

## Mise en page

Qui est à côté de qui se décide dans le `plan { … }` de la description, écrit par Claude selon les règles
de `SKILL.md` ; `layout.py` ne déplace jamais un bloc. Il garantit le reste : largeur au plus près du
texte (120 px au moins, largeurs proches rendues égales), même hauteur par rangée, écarts réguliers
comptés depuis le bord des blocs, bloc partagé étiré juste assez pour garder les flèches droites, aucun
étranger dans un cadre (refusé avec un message), liens à angle droit avec le moins de coudes et de
croisements. Un schéma mal composé se corrige dans le plan ; un défaut qui revient sur plusieurs plans,
dans `layout.py`.

## Ajouter un type de schéma

Les types sont une liste fermée, et c'est voulu : moins Claude a de choix, plus il va vite et plus les schémas se
ressemblent. `SKILL.md` est relu à chaque schéma : un type de plus ralentit tous les autres et donne une occasion de plus
de choisir le mauvais.

1. **Attendre deux cas réels** mal servis par les types existants, notés dans une issue.
2. **Une ligne dans le tableau de `SKILL.md`**, le reste de la syntaxe dans `references/<type>.md`.
3. **Une description dans `tests/references/`**, sans qu'aucun autre schéma de référence ne bouge.
4. **Un essai avec Claude, avant et après** : les demandes de `tests/demandes.md`, plus trois pour le nouveau type. Accepté si les
   types existants sont toujours choisis à bon escient, et si la médiane ne dépasse pas +10 % en tokens écrits et +20 % en durée.

## Tests

`python -m unittest discover tests` : lecture des descriptions, plan, tracé des liens, `--check`,
placement du kit et schémas de référence, sans navigateur ni Internet.

`tests/references.json` garde le dessin de chaque description de `tests/references/` et de chaque exemple : tant qu'il ne
change pas dans une PR, aucun ancien schéma n'a bougé. Changement voulu : `python tests/test_references.py --write`, puis
relire le diff. Les mêmes tests plafonnent le temps de placement et la taille de `SKILL.md`.

Un changement de règles dans `SKILL.md` ne se voit pas dans ces tests : l'essayer avec les demandes de `tests/demandes.md`. Un cas
rare s'explique dans le message du script (`die`, `ATTENTION`), au moment où il arrive, pas dans `SKILL.md`.

## Arborescence

```
.claude-plugin/      plugin.json, marketplace.json
SKILL.md             déroulé suivi par Claude
references/          charte visuelle, API du kit
examples/            un générateur Python par type de schéma (placement à la main)
tests/               tests des descriptions, du placement et de `--check`, schémas de référence
scripts/
├── spec.py          lit la description texte, choisit couleurs, formes et légende
├── layout.py        tire du plan (la grille écrite dans la description) tailles, écarts et tracé des liens
├── kit.py           fonctions de dessin (bibliothèque standard)
├── render.py        validation + rendu avec le navigateur installé
└── metrics.json     largeurs estimées des polices (remplacées par des mesures au 1er rendu)
```

## Rendu

`render.py` lance le navigateur sans interface, lui sert la page de rendu depuis `127.0.0.1` et
récupère le PNG. Le navigateur démarre pendant que le schéma se place. Des rendus simultanés prennent
chacun leur profil (`chrome-profile`, `chrome-profile-2`…, 8 au plus). Cache (mesures des polices, profil du navigateur) : `~/Library/Caches/drawthis`
(Mac), `%LOCALAPPDATA%\drawthis` (Windows), `~/.cache/drawthis` (Linux).

| Commande | Effet |
|---|---|
| `render.py - --out docs/diagrams/x.png` | lit une description sur l'entrée standard, place, valide, rend |
| `render.py x.txt --check` ou `x.gen.py --check` | place et valide, sans navigateur |
| `render.py x.gen.py --out docs/diagrams/x.png` | idem depuis un générateur Python |
| `render.py docs/diagrams/x.png --extract` | affiche la source intégrée au PNG |
| `render.py docs/diagrams/x.png` | re-rend le PNG depuis sa source intégrée |
| options | `--style classique`, `--no-embed`, `--browser CHEMIN`, `--scale N`, `--keep-scene` |
