---
name: drawthis
description: Crée ou met à jour des schémas présentables au style Excalidraw (workflow, architecture, cycle de vie, infra/homelab, séquence, matrice actuel → cible, structure), livrés en un seul PNG, depuis du code existant ou en planifiant une feature. À utiliser dès qu'un schéma, un diagramme, un flowchart, une archi ou une infra est demandé, et à proposer en une ligne à la fin d'un brainstorm ou d'un grilling quand l'idée comporte un déroulé, des états, des composants ou une infra. Pas pour un Mermaid, sauf demande explicite.
---

# drawthis — schémas Excalidraw

Un schéma = **un seul fichier PNG** : l'image, la scène Excalidraw (réouvrable sur excalidraw.com) et
sa source, pour les mises à jour. Tu écris **le contenu** et **le plan** (qui est à côté de qui) ; le
script choisit couleurs, formes, tailles, écarts, flèches, légende et date, puis vérifie.

## Dessiner

Ce fichier suffit : ne rien lire d'autre, ne rien vérifier ni installer par avance. Seule exception :
le début du README du projet, si sa langue n'est pas déjà connue (voir Contenu). Écrire la
description directement, sans brouillon : le soin va au plan. **Dans un même message, deux
appels à la suite** : la commande (outil Bash), puis la lecture du PNG qu'elle produit (chemins absolus, sans `cd`).

```
python3 <dossier du skill>/scripts/render.py - --out <repo>/docs/diagrams/<nom-court>.png <<'FIN'
workflow Alertes : cycle de vérification
début alarme = Alarme | toutes les 10 min
choix pause = En pause ?
étape recup = Récupération | page de recherche
ia tri = Tri | pertinence
fin fini = Terminé | badge à jour
alarme > pause
pause > fini : oui
pause > recup : non
recup > tri > fini
tri > recup : page suivante
plan {
alarme  pause  recup  tri
.       .      .      fini
}
FIN
```

Puis regarder vraiment l'image : contenu juste, lisible, bien rangé (rien qui se croise ou se chevauche,
pas de grand vide, pas de long détour). Tout va bien → livrer, sans retoucher pour une nuance. Sinon, ou
sur une ligne `ATTENTION`, corriger, le plus souvent en déplaçant un mot du plan, sans renvoyer la
description : `render.py <schéma>.png --sub "ancien texte" "nouveau texte"` (répétable, retours à la
ligne permis), puis relire le PNG dans le même message. 3 essais au plus ; s'il reste un défaut, le dire.

## Écrire la description

Première ligne : `<type> <Titre> {options}`. Une ligne par bloc : `rôle id = Titre | sous-titre {attributs}`.
Une ligne par lien : `a > b : libellé` ; `a, b > c` et `a > b > c` sont permis (le libellé va au dernier
lien). Un lien se lit « a libellé b » : `worker > file : consomme`, pas l'inverse. Un appareil commandé reçoit
la flèche (`broker > pompe`), un capteur l'envoie (`sonde > broker`). `~>` = pointillés,
`a -- b` = trait sans flèche (câble).
Boucles, points de début et de fin, légende : automatiques.

| Type | Rôles | Pour montrer |
|---|---|---|
| `workflow` | `début` `étape` `ia` `choix` `fin` `ignoré` `erreur` | un déroulé |
| `architecture` | `client` `service` `ia` `données` `externe` | qui parle à qui |
| `infra` | `appareil` `service` `passerelle` `externe` `disque` (interne) `stockage` (externe, NAS, distant) `manque` | machines, réseau, sauvegardes |
| `cycle` | `initial` `actif` `attente` `erreur` `terminé` | les états d'un objet |
| `séquence` | `acteur` `composant` `stockage` | des échanges dans le temps |
| `structure` | `zone` | de quoi c'est fait |
| `matrice` | `gardé` `modifié` `nouveau` `retiré` | actuel → cible |

**Aucun type ne répond à la question** (hiérarchie, planning, modèle de données, carte mentale, maquette) : ne pas forcer
dans `architecture`. Le dire en une ligne, proposer le type le plus proche, un tableau ou un Mermaid, et attendre la
réponse. « Dessine direct » → le type le plus proche, et le dire à la livraison.

- Cadre (zone, machine, lieu), 2 niveaux au plus : `cadre srv = Serveur · Debian {` … `}` ; un lien peut viser un cadre.
  Pour montrer à qui est chaque partie (équipes, organisations), ou sur demande : option `{par zone}` (`architecture`,
  `infra`). Le script donne à chaque cadre une teinte, à ses blocs une teinte voisine : c'est voulu, n'écrire aucune couleur.
- Attributs de bloc : `{prévu}` (pointillés), `{vert chiffré}` (badge de statut : couleur + texte),
  `{vert}` (couleur du bloc). Plusieurs : `{prévu, jaune à confirmer}`. Couleurs de bloc : gris, bleu, vert,
  jaune, rouge, violet, blanc.
- Attributs de lien : `{prévu}`, ou une couleur pour distinguer des réseaux ou des usages : `pc ~> srv : VPN {bleu}`.
  Couleurs de lien : noir, gris, bleu, orange, rouge, vert.
- Nom en légende, si celui déduit ne convient pas : `légende vert = libre` (bloc), `légende >bleu = câble`
  (trait plein), `légende ~orange = sauvegarde` (pointillés).
- `note id = texte` ou `note id > bloc = texte` : post-it, pour un fait hors du flux ; à placer dans le plan. `sous-titre = …` : contexte, jamais une date.
- Options : `{en}`, `{classique}` (trait net), `{sans titre}`, `{sans date}`, `{par zone}`, `{sans légende}` (sur demande, et sans ligne `légende …`), `{date 19 déc. 2026}` ;
  support : `{diapo}`, `{a4}` ou `{readme}`, le script vérifie alors la taille du texte affiché.
- Charte du projet, si elle est déjà connue (demande, `CLAUDE.md`, fichier déjà lu) ; ne la chercher que si on la
  demande. Ligne `palette bleu=#3b5bdb violet=#0b7285`, pour `bleu`, `violet`, `vert`, `gris`, `orange` ; couleur
  principale sur `bleu` (sur `violet` dans une `infra` ou une `séquence`). Pas de palette pour un thème par défaut
  (Tailwind, shadcn) ni pour un schéma qui couvre plusieurs apps. `ATTENTION : couleurs trop proches` → retirer de la
  ligne la couleur indiquée.

## Composer le plan

Obligatoire pour `workflow`, `architecture`, `infra` et `cycle` : une grille, un mot = un bloc, `.` = case
vide. C'est elle qui fait un beau schéma. Exemple, pour une architecture :

```
architecture Suivi de colis
client site = Site | React
client appli = Appli | Flutter
cadre srv = Serveur {
service api = API | FastAPI
données base = Base | PostgreSQL
données file = File | Redis
service worker = Worker | Celery
}
externe sms = Service SMS
site, appli > api : HTTPS
api > base : lit et écrit
api > file : ajoute une tâche
worker > file : consomme
worker > sms : prévient
plan {
site   api  base    .
appli  api  file    .
.      .    worker  sms
}
```

1. **Un axe.** Chemin principal sur une seule ligne droite, de gauche à droite (demandeurs, services, données,
   externes ; étapes d'un `workflow`), 5 colonnes au plus ; la suite d'un long déroulé passe à la rangée du dessous.
   En vertical, seulement sur demande ou en A4 : de haut en bas ; plus de 8 rangées : les étapes simples du début sur
   la première rangée, de gauche à droite, puis descendre depuis la dernière.
2. **Liés = voisins**, sur la même rangée ou la même colonne, sans bloc entre eux : la flèche est
   droite. Chercher la grille où le plus de liens sont droits et où aucun ne se croise.
3. **Pairs alignés** : les blocs de même rôle dans une même colonne (ou rangée), les uns sous les autres.
4. **Bloc partagé étendu** : son mot répété en face de chacun de ses voisins (`api` ci-dessus, un
   broker, une base lue par trois services). Les cases répétées forment un rectangle. Un bloc qui n'a
   qu'un voisin de ce côté garde une seule case ; un `choix`, un `début`, une `fin` aussi, toujours. Une file qui mène à un cadre se répète tout entière
   sur les mêmes rangées (`switch carte`, `switch carte`) : ses blocs gardent leur hauteur.
5. **Choix** : la suite normale dans le sens de lecture, l'autre issue sur le côté (dessous ; à droite en vertical), au
   plus près de l'endroit où elle rejoint le flux. Deux boucles ou plus : de côtés différents.
6. **Cadre** = rectangle de cases sans aucun étranger dedans ; ce qui est dehors se range sur les bords,
   en face du bloc auquel il est lié.
7. **Compact** : environ deux fois plus large que haut, pour se lire en plein écran ; pas de rangée pour un seul bloc
   isolé s'il tient ailleurs, grands trous à combler. Sans liens (inventaire) : grille pleine, dans l'ordre de lecture.
8. Support connu : A4 → en vertical, 2 ou 3 colonnes. README → 4 colonnes au plus, 2:1 ou plus large, libellés d'un
   ou deux mots. Diapo → 4 colonnes et 3 rangées au plus (à 5 colonnes, le texte est trop petit), mêmes libellés ;
   au-delà de 8 blocs, réunir d'abord ceux qui ont le même voisin (`Site, appli`, `Sorties | e-mails, PDF, agenda`). Si
   `ATTENTION` dit le texte trop petit : resserrer le plan, puis, sur une diapo trop haute, `{sans légende}` ; sinon vue
   d'ensemble + détail. Un libellé raccourci doit rester juste.

Les points de début et de fin d'un `cycle` s'ajoutent seuls, hors du plan.

## Autres types

```
séquence Recherche d'annonces          structure Image Docker : contenu
acteur u = Utilisateur                 cadre image livrée {
composant api = API                    zone gris Base = node:20-slim
stockage base = Base                   zone violet Dépendances = node_modules/ ; …
u > api : GET /annonces                zone bleu Code = dist/
loop chaque page {                     }
api > base : SELECT
base ~> api : lignes                   matrice Outillage : actuel → cible
}                                      modifié Doc = README | épars > Site | un seul endroit
api ~> u : JSON                        retiré Suivi = Tableur | à la main
```

Séquence : liens dans l'ordre, `~>` = réponse, blocs `loop` / `opt` / `alt cond {` avec `sinon cond` ; `a > a : …` =
étape interne ; `note id > a = texte`, à sa place dans l'ordre, se pose à côté de `a`.
Matrice : `colonnes = Avant > Après` renomme les deux colonnes (sinon « Aujourd'hui », « Cible »).
Séquence, structure, matrice : `note id = texte` se pose sous le schéma (un total, une réserve) ; ni `{attributs}`, ni plan.
Structure : `colonne Titre` pour comparer côte à côte, feuilles séparées par ` ; `, `texte …` entre deux cadres.

## Contenu

- Un schéma = une question, **12 à 15 blocs au plus** ; au-delà, vue d'ensemble + schémas de détail.
- **Rien d'inventé** : un sous-titre ou un libellé dit un fait de la demande ou du code, sinon pas de sous-titre.
- **Titre** : le sujet avec les mots de la demande (« Commande en ligne : traitement »), 60 caractères au
  plus, sans phrase ni nom de type. Bloc : 1 à 3 mots, le détail (techno, rôle, rythme) en sous-titre.
- Un bloc = ce qui tourne ou stocke à part. Une bibliothèque ou un modèle chargé dans un service va dans
  son sous-titre (`ia worker = Worker | Whisper small`).
- Une fin négative (refus, abandon) : `fin x = Refusée {rouge}` et `légende rouge = refus`.
- Une décision = un `choix` (« Stock suffisant ? »), jamais un post-it. Une routine réutilisée = un
  seul bloc, plusieurs flèches entrantes.
- Libellés de lien seulement s'ils apportent quelque chose : oui / non, rythme, protocole, ou ce qui passe en
  2 à 4 mots (« envoie l'audio », plus clair que « HTTP »). Dans un `cycle`, chaque transition dit son déclencheur.
  Un fait s'écrit une fois : sur la flèche (« après 14 jours ») ou dans le bloc, pas les deux.
- Une couleur de lien = un sens, le même partout : tous les câbles pareils, l'alimentation dans une autre couleur.
- Bus d'événements, broker : `service` ; `données` pour ce qui conserve (base, fichiers, file, cache).
- **La source est publique**, lisible dans le PNG : rien qui soit absent du schéma, ni IP, nom d'hôte,
  secret ou nom de personne que la demande ne donne pas à montrer. `--no-embed` seulement sur demande.
- Langue du schéma, la première qui répond : celle demandée ; celle que fixe le `CLAUDE.md` du projet (ne
  jamais l'y écrire soi-même) ; celle du document qui reçoit le schéma ; celle du README du projet ; sinon
  français. La langue de la conversation ne compte pas. En anglais : tous les textes, et l'option `{en}`.
- Excalidraw toujours ; Mermaid seulement sur demande, ou accepté faute de type.
- Dans un repo : `docs/diagrams/<nom-court>.png`, rien d'autre. Hors repo : proposer un emplacement.

## Avant de dessiner

- **Format** : ne pas le demander, ne pas en parler. Rien de précisé → schéma complet, en largeur, sans support. La
  demande dit où il va → s'y adapter : dans un README → `{readme, sans titre, sans date}` ; trop grand → vue
  d'ensemble dans le README, schéma détaillé à part, en lien. Diapo, présentation → `{diapo, sans titre, sans date}`.
  Document A4, à imprimer → `{a4}`. Deux endroits → deux PNG, `<nom>-a4.png` et `<nom>-diapo.png`, chacun avec son plan.
- **Idée pas encore codée** : interview d'abord (skill `grill-me` s'il existe ; sinon questions par
  2-3, du général au détail), puis résumé à valider. « Stop, dessine » l'arrête.
- **Depuis le code** : lire points d'entrée, appels entre modules, stockage, états.
- **Aperçu texte à valider** (blocs, liens, type) si le schéma vient du code ou dépasse 8 blocs, sauf
  après une interview validée. « Dessine direct » / « montre-moi d'abord » l'emportent.
- **Mise à jour** : `render.py <schéma>.png --extract` affiche la source (rien d'autre à lire), puis `--sub`
  comme ci-dessus : ajouter un bloc = remplacer une ligne par elle-même suivie des nouvelles, et lui
  donner une case du plan. Source en
  Python (`from kit import`, anciens schémas) : pareil, positions calculées à la main ; API :
  `references/format-excalidraw.md`. Garder langue, style et format, sans ajouter ni support ni palette.

## Livrer

Deux lignes au plus : « Schéma prêt » + chemin ; dans un repo, proposer l'intégration (jamais d'office).
Ajouter seulement ce qui a été laissé hors du schéma (dont une légende retirée), la charte appliquée et d'où elle
vient (avec la couleur écartée, s'il y en a une), ou un défaut restant. Ne pas décrire le schéma, sauf si une analyse
est demandée.

## Si ça coince

- Forme que la description ne permet pas : générateur Python placé à la main, voir `references/charte.md`, `references/format-excalidraw.md` et `examples/`.
- Pas de Python → le dire (sous Windows, `python`, `py` ou `uv run python` peuvent exister). Pas de
  navigateur → demander le chemin de Chrome ou Edge, le passer avec `--browser`.
- `bibliothèque Excalidraw non chargée` → il faut Internet (esm.sh) : relancer en autorisant le réseau.
- `serveur local impossible`, ou autre blocage du sandbox de Claude Code (macOS, Linux) → relancer
  soi-même hors sandbox (`dangerouslyDisableSandbox: true`, l'utilisateur valide), sans lui faire
  taper la commande ni modifier ses réglages.
