---
name: drawthis
description: Crée ou met à jour des schémas présentables au style Excalidraw (workflow, architecture, cycle de vie, infra/homelab, séquence, matrice actuel → cible, structure), livrés en un seul PNG, depuis du code existant ou en planifiant une feature. À utiliser dès qu'un schéma, un diagramme, un flowchart, une archi ou une infra est demandé, et à proposer en une ligne à la fin d'un brainstorm ou d'un grilling quand l'idée comporte un déroulé, des états, des composants ou une infra. Pas pour un Mermaid, sauf demande explicite.
---

# drawthis — schémas Excalidraw

Un schéma = **un seul fichier PNG**. Il contient l'image, la scène Excalidraw (réouvrable sur
excalidraw.com) et le générateur Python qui l'a produit (pour les mises à jour).

Fichiers du skill (chemins relatifs au dossier de ce skill) :
- `references/charte.md` : couleurs par type de schéma, formes, flèches, recettes. **À lire avant de dessiner.**
- `references/format-excalidraw.md` : API du kit.
- `examples/*.gen.py` : un générateur par type de schéma. **Partir de l'exemple le plus proche.**
- `scripts/kit.py` : fonctions de dessin. `scripts/render.py` : validation et rendu.

## Lancer les commandes

`python3 <dossier du skill>/scripts/render.py …` (Windows : `python` ou `py` si `python3` n'existe pas).
Toujours seule et en chemins absolus, sans `cd …&&` devant : les règles d'autorisation de
l'utilisateur ne reconnaissent la commande que sous cette forme.
Aucune installation : bibliothèque standard Python + le navigateur déjà installé (Chrome, Edge…).
Ne rien vérifier ni installer par avance. Si une commande échoue :
- pas de Python → le dire en une ligne (sur Windows, `py` ou `uv run python` peuvent exister) ;
- pas de navigateur trouvé → demander le chemin de Chrome/Edge et le passer avec `--browser` ;
- `bibliothèque Excalidraw non chargée` → le rendu a besoin d'Internet (esm.sh) : relancer en
  autorisant le réseau pour cette commande ; sinon livrer seulement le générateur et le dire.
- `serveur local impossible`, ou autre blocage du sandbox de Claude Code (macOS, Linux) → relancer
  soi-même la même commande hors sandbox (`dangerouslyDisableSandbox: true`, l'utilisateur valide).
  Ne pas lui faire taper la commande ni modifier ses réglages.

## Règles générales

- **Excalidraw par défaut, toujours.** Mermaid seulement sur demande ; le suggérer en une ligne
  uniquement pour un petit schéma (< 6 blocs) destiné à un README.
- **Langue : français par défaut**, anglais si demandé pour ce schéma (`Diagram(..., lang="en")`).
  À la mise à jour, garder la langue du schéma. Tous les schémas d'un projet en anglais seulement si
  le `CLAUDE.md` du projet le dit ; ne jamais l'y écrire sans demande explicite. La langue vaut
  pour tous les textes du schéma (titre, blocs, libellés, légende) ; noms propres et code restent
  tels quels.
- **Style : `croquis` par défaut**, `classique` sur demande (`Diagram(..., style="classique")`).
- **Fichiers** : dans un repo → `docs/diagrams/<nom-court>.png`, rien d'autre. Le générateur se
  travaille dans le scratchpad (ou un dossier temporaire) et finit intégré au PNG. Hors repo →
  proposer un emplacement, par défaut le dossier courant.
- **Le générateur est public** : il finit dans le PNG, et quiconque reçoit l'image peut le lire.
  Il ne contient donc rien d'absent du schéma (IP, nom d'hôte, chemin, secret, nom de personne,
  détail métier) ; commentaires limités à la mise en page. `--no-embed` seulement sur demande.
- **Pas d'intégration automatique** dans un README ou une doc : la proposer en une ligne à la fin.
- **12 à 15 blocs maximum** ; au-delà, vue d'ensemble + schémas de détail.

## Déroulé

### 1. Cadrer

Support : demander si le schéma va dans un document (A4 portrait), une diapo (16:9) ou les deux,
sauf si la demande ou le contexte le dit déjà (README, doc du repo). À la mise à jour, garder le
format du schéma. Pour les deux : recette « Deux supports » de la charte.

Mode :
- **Planification** (feature ou idée pas encore codée) → étape 2.
- **Depuis le code** : lire le code (points d'entrée, appels entre modules, stockage, états) → étape 3.
- **Mise à jour** : `render.py <schéma>.png --extract` affiche le chemin du générateur extrait ;
  le modifier en gardant disposition, langue et style → étape 5 (même `--out` que le PNG d'origine).

Type : workflow, architecture, cycle de vie, infra, séquence, matrice ou structure (voir la charte).

### 2. Interview (mode planification)

- **Si le skill `grill-me` est disponible, lui déléguer l'interview**, puis reprendre ici pour le résumé.
- Sinon : questions par vagues de 2-3, du général au détail (but et utilisateur → déclencheur et
  étapes → décisions et erreurs → états, données, dépendances → limites et « plus tard »). Pas de
  maximum ; relever incohérences et trous. « Stop, dessine » arrête l'interview.
- Avant de dessiner : **résumé en quelques lignes** à valider. En mode plan de Claude Code, la
  validation du plan en tient lieu.

### 3. Aperçu ou dessin direct

| Situation | Action |
|---|---|
| après un interview validé, ou petit schéma clair (≤ 8 blocs) | dessin direct |
| depuis le code, ou > 8 blocs | **aperçu d'abord** |

L'utilisateur peut forcer : « dessine direct » / « montre-moi d'abord ».
Aperçu = mini-croquis texte (blocs, liens, branches) + une ligne : type · style · langue · nombre de
blocs. Il valide le **contenu** ; pour une question de style ou de couleurs, montrer un vrai rendu.

### 4. Écrire le générateur

1. Lire `references/charte.md` et l'exemple le plus proche dans `examples/` (une fois par session).
2. Écrire `<nom>.gen.py` dans le scratchpad sur le modèle de l'exemple : `from kit import Diagram`,
   blocs placés par leur centre (un `cx` par colonne, un `cy` par rangée, en s'aidant de
   `Diagram.size_for` et des `bottom` / `right` des blocs déjà posés), flèches, légende, `d.save()`.
3. Générateur public (voir Règles générales) : noms de variables tirés des blocs visibles,
   commentaires sur la disposition seulement.

### 5. Valider et rendre (boucle obligatoire)

```
python3 <dossier du skill>/scripts/render.py <nom>.gen.py --check
python3 <dossier du skill>/scripts/render.py <nom>.gen.py --out docs/diagrams/<nom>.png
```

1. `--check` : corriger toute erreur ; traiter chaque avertissement (chevauchement, croisement,
   flèche à travers un bloc ou un post-it, texte trop large, texte posé sur un trait, pointes
   entassées, couleur hors charte) sauf s'il est voulu.
2. Rendu, puis **ouvrir le PNG avec l'outil de lecture d'image et le regarder vraiment** :
   lisibilité, flèches qui traversent, éléments collés, équilibre, sens de lecture.
3. Corriger le générateur, relancer. 3 itérations maximum ; s'il reste un défaut, le dire.

### 6. Livrer

Réponse courte, 4 lignes maximum :
1. « Schéma prêt » + chemin du PNG.
2. Seulement si utile : ce qui a été volontairement laissé hors du schéma, ou un défaut restant.
3. Dans un repo : proposer l'intégration en une ligne.

Ne pas décrire le contenu du schéma (pas de tableau, pas d'explication des flèches) : le PNG suffit.
Exception : si l'utilisateur demande une analyse ou une critique du schéma, y répondre sans cette
limite de 4 lignes.
