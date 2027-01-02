# Charte visuelle (style C)

Source de vérité pour tout schéma. Le kit (`scripts/kit.py`) applique déjà les tailles, traits et
couleurs : ce fichier dit **quoi choisir**. `render.py --check` signale les couleurs hors charte.

## Principes

- **Un schéma = une question** : comment ça se déroule / qui parle à qui / quels états / quelle infra /
  quels échanges dans le temps / qu'est-ce qui change / de quoi c'est fait.
- **≤ 12-15 blocs.** Au-delà : une vue d'ensemble + des schémas de détail.
- **Une couleur par type de bloc**, fixée par le tableau du type de schéma ci-dessous, expliquée dans
  la légende. La couleur ne porte jamais seule le sens : forme, pointillés ou « ✦ » la doublent.
- **Sens de lecture** : de gauche à droite, plus large que haut : en plein écran, un schéma vertical s'affiche plus
  petit. De haut en bas : structure, séquence, et les autres en A4 ou sur demande (« en vertical »).
  Dans un README : 4 colonnes au plus, 2:1 ou plus large (GitHub affiche l'image sur toute la largeur : un schéma
  vertical oblige à scroller).
- **Cartouche** par défaut : titre 28 centré au-dessus du contenu, sous-titre facultatif 16 gris
  juste en dessous, et « Mis à jour le 3 déc. 2026 » (en : « Updated Dec 3, 2026 »)
  14 gris clair en pied de page, en bas à droite.
  Le titre identifie le sujet, il n'explique pas le schéma : « Sujet : précision », la précision
  seulement si elle distingue (composant, version, « actuel → cible »). 60 caractères au plus,
  sur une ligne, sans point final. Ex. « Serveur de jeu : sauvegarde nocturne »,
  « API de réservation : actuel → cible », « Capteurs météo ». Pas de phrase explicative
  (« Comment… », « Ce qui… », « …, et ce qui… ») ni de type écrit en mot (« workflow »).
  Le sous-titre donne le contexte (version, périmètre), pas l'identité, et jamais de date :
  la seule date du schéma est celle du pied. Si les faits datent d'un autre jour que le rendu,
  passer leur date : `Diagram(..., date="19 déc. 2026")`.
  En anglais : même format, sans espace avant les deux-points, capitale au premier mot
  seulement. Ex. « Game server: nightly backup », « Booking API: current → target »,
  « Weather sensors ». Pas de « How… », « What… », « …, and what… ». Sans
  cartouche (`header=False`, qui retire titre, sous-titre et date) quand le PNG est intégré à un
  README ou à une doc qui porte déjà le titre. `date=False` retire seulement la date (rendu final).
  **Légende**, centrée sous le contenu, dès qu'il y a plus de 3 couleurs ou des pointillés ;
  `{sans légende}` la retire, sur demande.

## Palette

| Nom (kit) | Fond | Trait |
|---|---|---|
| `gris` | `#e9ecef` | `#868e96` |
| `blanc` | `#ffffff` | `#1e1e1e` |
| `bleu` | `#a5d8ff` | `#1971c2` |
| `violet` | `#d0bfff` | `#6741d9` |
| `jaune` | `#ffec99` | `#f08c00` |
| `vert` | `#b2f2bb` | `#2f9e44` |
| `rouge` | `#ffc9c9` | `#e03131` |
| `note` (post-it) | `#fff3bf` | `#fab005` |

Texte `#1e1e1e`, sous-titres et libellés `#495057`, cadres et éléments prévus `#868e96`.
Liens colorés (kit `color=`) : `noir`, `gris` (prévu), `bleu` (boucle, premier réseau), `orange`
(second réseau, sauvegarde), `rouge` (relance après erreur), `vert`.
Fond du schéma : toujours blanc (jamais transparent).
Type Structure seulement : teintes claires sans trait (kit `TINTS`), zone = teinte la plus claire,
feuille = un cran plus soutenue, pour `gris`, `bleu`, `violet`, `jaune`, `vert`, `rouge`.

**Couleurs par zone** (`{par zone}`, kit `ZONES`) : la couleur dit à qui est la partie, et non le rôle du bloc. Chaque cadre de
premier niveau reçoit une famille, dans l'ordre : bleu, cyan, orange, violet, vert, jaune. Ses blocs prennent une teinte
**voisine** de la sienne (moins de 60° d'écart : bleu et cyan, orange et rose), ses données une seconde ; des teintes opposées,
comme des blocs bleus sur un fond jaune, jurent. Le bord du cadre est plus clair que celui des blocs, son nom est en noir.
Externe et passerelle restent blancs, un manque reste rouge, un bloc hors cadre est gris. Le nom du cadre suffit : pas de rôle
en légende. Ni ligne `palette`, ni blocs recolorés. Seulement si le schéma répond à « à qui c'est », ou sur demande.

**Charte d'un projet** : `palette bleu=#3b5bdb violet=#0b7285` (kit `palette={"bleu": "#3b5bdb"}`) remplace `bleu`,
`violet`, `vert`, `gris` ou `orange` partout : blocs, liens, zones, légende. Une couleur non citée reste d'origine, le rôle
de chacune ne change pas. Le kit calcule le fond (une teinte claire où un sous-titre reste lisible) et fonce le trait
juste assez pour qu'il se lise sur blanc. Ne changent jamais : `rouge` et `jaune`, qui alertent ; `blanc` et le texte
des blocs ; le `vert` d'un badge de statut. `render.py` prévient si la charte ne change rien au schéma, ou si elle rend
deux de ses couleurs trop proches (plus que le bleu et le violet d'origine) : en retirer une de la palette.

## Couleurs par type de schéma

| Type | Couleurs |
|---|---|
| **Workflow** | déclencheur `gris` (ellipse) · étape `bleu` · décision `jaune` (losange) · fin `vert` (ellipse) · ignoré / abandon `gris` · erreur `rouge` |
| **Architecture** | client, utilisateur `gris` · service `bleu` · données `violet` (cylindre) · externe `blanc` |
| **Infra / homelab** | appareil, utilisateur `gris` · service hébergé `violet` · passerelle, externe `blanc` · disque interne `bleu` · disque externe ou distant `violet` |
| **Cycle de vie** | état initial `gris` · actif `bleu` · en attente / pause `jaune` · erreur `rouge` · terminé `vert` · point plein = début, double cercle = fin |
| **Séquence** | acteur humain en bonhomme · composant `blanc` · stockage `violet` · déclencheur `gris` |
| **Structure** | une couleur par type de partie, la même partout dans le schéma (ex. dépendances `violet`, code `bleu`) ; `gris` pour la base ou l'en-tête |
| **Écart / matrice** (actuel → cible) | actuel `gris` · gardé `vert` · modifié `jaune` · nouveau `bleu` · retiré `rouge` en pointillés |

Statuts (badges sous le bloc) : bon état `vert` (« chiffré »), problème `rouge` (« non chiffré »,
« aucune sauvegarde »), à vérifier / prévu `jaune`.

Conventions transverses :
- **« ✦ » en tête du titre** = étape ou composant réalisé par un modèle IA (garde la couleur de son type).
- **Pointillés sur le bloc** = prévu, pas encore en place (+ badge « prévu » si ce n'est pas évident).
- **Rouge en pointillés** = n'existe pas : manquant (devrait exister) ou retiré (matrice).
- **Une décision du flux = un losange, jamais un post-it**, même pour tenir dans les 12-15 blocs
  (au-delà, découper). Le post-it sert aux faits hors du flux : arrêt, limite, cas rare.
- **Une routine réutilisée = un seul bloc.** Quand le schéma décrit du code (existant ou prévu), une
  routine appelée depuis plusieurs endroits apparaît une seule fois, avec plusieurs flèches entrantes.

## Blocs

| Concept | Forme (kit `shape=`) | Taille (calculée par le kit) |
|---|---|---|
| étape, service, état, machine | `rect` arrondi | largeur = texte mesuré le plus long + 48, min 160 ; hauteur 76 (titre + sous-titre) ou 56 |
| déclencheur, début/fin de workflow | `ellipse` | taille du rectangle × 1,4 |
| décision | `diamond` | taille du rectangle × 1,8 ; question courte avec « ? », `\n` si > 12 caractères |
| base de données, disque | `cylinder` | rectangle + 32 de haut ; `dashed=True` pour un disque prévu |
| zone, machine qui héberge, frontière | `container` (pointillés gris, ou colorés avec `{par zone}`) | autour des blocs, marge 30-40, nom en haut à gauche (`label_pos=` pour un autre coin si une flèche passe dessus) ; 2 niveaux max |
| statut | `badge` | sous le bloc ; les cadres l'englobent |
| remarque | `note` (post-it) | ligne de rappel pointillée vers le bloc concerné |
| partie d'une structure | `zone` (teinte claire sans trait, titre 20, feuilles mono pleine largeur) | largeur commune `w=` par colonne ; feuille 44 de haut, plus haute pour un contenu lourd |
| ordre d'étapes | `num` (pastille noire) | contre la flèche, quand l'ordre n'est pas évident |

Texte : titre de bloc 20 noir (1 à 3 mots), sous-titre 16 gris (techno, rôle ou détail court).
Trait 1 sur les formes, 1,5 sur les liens.

Blocs reliés par une flèche aller et une flèche retour : **même largeur**, pour que les deux traits
restent droits.

## Flèches et libellés

- Le kit route les flèches : droites si alignées, sinon coudées à angle droit. `via=[...]` pour
  imposer un passage (boucles, contournements).
- **Arrivées multiples sur un même bord** : écartées et ordonnées automatiquement pour éviter les croisements. Au-delà de 3 arrivées,
  agrandir le bloc ou répartir sur un autre bord.
- **Libellé à côté du trait, jamais dessus** : au-dessus d'un segment horizontal, à droite d'un
  segment vertical (à gauche pour une boucle de retour à gauche). Sur une flèche courte (< 60 px),
  c'est le libellé qui va à côté, la flèche ne s'allonge pas pour lui.
- Libellés seulement s'ils apportent quelque chose : branches oui / non, boucles, protocoles, rythmes.
- Boucles et retours : pointillés `bleu`, tracés à l'extérieur du flux principal (côté gauche en
  vertical, au-dessus en horizontal). Relance après erreur : `bleu` aussi, ou `rouge`.
- **Lien vers une zone entière** (VPN vers « Chez moi ») : la flèche vise le cadre, elle s'arrête à
  son bord.
- Les flèches ne traversent ni bloc ni texte ; elles peuvent traverser un bord de cadre.

## Placement

- Grille implicite : écart de 60-80 entre blocs, 110-130 entre rangées ou colonnes chargées.
- Colonnes : un `cx` par colonne, les blocs d'une même colonne partagent leur centre.
- **Bloc hors de tout cadre** (manque, post-it, externe) : dans une colonne de marge à droite des
  cadres, aligné sur ce qu'il concerne, sinon en bas.
- Ne jamais poser un texte sur une ligne de vie, une flèche ou un bord de cadre (`--check` le repère).

## Supports

`{diapo}`, `{a4}` ou `{readme}` sur la première ligne (kit `support=`) : `render.py` calcule la taille d'un texte de 16
une fois le schéma posé sur son support, l'arrondit à l'unité et prévient sous le minimum. Sans support, rien n'est vérifié.

| Support | Zone utile | Texte affiché, au moins | Schéma au plus, marges comprises |
|---|---|---|---|
| `diapo` | 1760 × 860 px (1920 × 1080 moins le titre et les marges) | 22 px | 1280 × 625 |
| `readme` | 830 px de large (page d'un dépôt GitHub) | 10 px | 1328 de large |
| `a4` | 482 × 700 pt (debout, moins des marges de 2 cm et une ligne de titre) | 7 pt | 1102 × 1600 |

Resserrer le plan compte plus que grossir le texte : sur une diapo, un même workflow de 5 blocs passe de 14 px en
colonne à 28 px replié sur deux rangées, contre 19 px en colonne avec un texte une fois et demie plus gros.

## Recettes par type

**Deux supports** (document et diapo) : deux PNG, `<nom>-a4.png` disposé à la verticale et
`<nom>-diapo.png` à l'horizontale, avec les mêmes blocs, textes, couleurs et liens ; seule la
disposition change, sauf des petits blocs à réunir pour tenir sur la diapo. Toujours les mettre à jour ensemble.

**Workflow en vertical** (A4, ou sur demande) : colonne principale au centre ; branches (« oui » vers une action
annexe) dans une colonne à droite ; boucle de retour par la gauche (`via=[(x_gauche, y_dep), (x_gauche, y_arr)]`).

**Architecture** : cadres par zone (clients / serveur / externe) de gauche à droite, données
(cylindres) côté droit du serveur, externes hors cadre à droite.

**Infra** : un cadre par lieu, un cadre par machine qui héberge des services (« Nom · OS »), services
dedans ; disques en cylindres (interne `bleu`, externe `violet`) ; liens réseau colorés et en
pointillés, nommés dans la légende ; pas d'IP, de nom d'hôte ou de secret sauf demande.

**Cycle de vie** : un bloc par état, transitions libellées par un verbe court (« activer »,
« archiver »). Aller / retour entre deux états : deux flèches parallèles, libellés de part et d'autre.

**Séquence** : participants en ligne (`participants`, même largeur), acteur humain en bonhomme
(`actor`), lignes de vie pointillées (`lifelines`). Messages horizontaux espacés de 50-80 px
(`message`), retours en pointillés (`reply=True`), barre d'activation sur le participant qui traite
(`activation`, avec `dx=7` sur les messages). Cadres `loop` / `alt` / `opt` (`frame`) avec onglet et
condition entre crochets, placés avant la première ligne de vie du cadre ; `separator` pour les
branches d'un `alt`. Ordonner les participants pour que les messages fréquents soient voisins ; un
libellé ne doit pas dépasser la ligne de vie suivante.

**Structure** (« de quoi c'est fait ») : format de fichier ou de paquet, requête, image Docker,
page, monorepo, config. Pas de flèches : l'imbrication dit « contient », l'ordre de haut en bas
dit « vient avant ». Cadres en pointillés (`container(..., mono=True)`) = frontière physique
(fichier, segment, étape) ; zones (`zone`) = parties, empilées avec 18 d'écart ; feuilles en
chasse fixe = identifiants tels qu'écrits dans le code (« … » pour une répétition). Exception aux
2 niveaux de cadres : cadre > zone > feuilles est permis. La hauteur d'une feuille peut suggérer
un poids, à l'intérieur d'un même cadre seulement : ne jamais comparer la hauteur totale de deux
colonnes. Comparaison actuel → cible : deux colonnes côte à côte, titre de colonne 24, mêmes
couleurs des deux côtés ; un passage entre cadres s'écrit en mono gris 14 entre eux, pas en
flèche. Pas de légende : les titres des zones suffisent. Style `classique` conseillé.

**Écart / matrice** : première colonne = noms des lignes (texte 20, aligné à gauche), en-têtes de
colonnes (« Aujourd'hui », « Cible »), cellules de même largeur (calculée sur le texte le plus long),
flèche grise de l'actuel vers la cible (pointillée vers un retrait).
