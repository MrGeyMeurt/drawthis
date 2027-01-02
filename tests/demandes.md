# Demandes d'essai

Pour comparer `SKILL.md` avant et après un changement de règles : même demande, une session neuve par version, puis les deux
PNG jugés sans savoir lequel est lequel. Deux passages par demande : un écart vu une seule fois est souvent du hasard.

À regarder : type choisi, corrections après le premier rendu, `ATTENTION` restantes, mise en page, durée, tokens écrits. Ces
demandes sont connues : pour juger un réglage fait sur elles, en écrire de nouvelles.

| | Demande | Attendu |
|---|---|---|
| 1 | Dessine direct le déroulé d'un remboursement : le client envoie sa demande, un modèle d'IA lit la facture, si elle est illisible on la redemande au client. Au-dessus de 200 € un responsable valide ou refuse, en dessous c'est automatique. Ensuite virement, puis e-mail de confirmation. | `workflow` |
| 2 | Dessine direct l'archi d'une appli de covoiturage : appli Flutter et site React, API FastAPI, PostgreSQL, Redis pour la file de tâches, un worker qui envoie les notifications par Firebase, et un service de cartes externe appelé par l'API. API, base, file et worker tournent sur le même serveur. | `architecture` |
| 3 | Dessine direct mon installation : box, switch, un mini-PC sous Proxmox avec Home Assistant et Nextcloud, un NAS qui reçoit la sauvegarde du mini-PC chaque nuit, un disque USB débranché où je copie le NAS une fois par mois, et mon portable qui accède au mini-PC en VPN quand je ne suis pas là. | `infra` |
| 4 | Dessine direct les états d'un billet de concert : réservé, payé, expiré s'il n'est pas payé en 15 minutes, mis en revente puis de nouveau payé quand quelqu'un l'achète, scanné à l'entrée, remboursé si le concert est annulé. | `cycle` |
| 5 | Dessine direct ce qui se passe quand on se connecte avec Google : le navigateur demande la connexion au site, qui le renvoie vers Google. L'utilisateur accepte, Google renvoie un code, le site l'échange contre un jeton, cherche l'utilisateur dans sa base, le crée s'il n'existe pas, puis ouvre la session. | `séquence` |
| 6 | Dessine direct de quoi est fait un fichier EPUB : c'est un zip avec mimetype en premier, META-INF/container.xml qui dit où est le fichier OPF, puis un dossier OEBPS avec content.opf (métadonnées, liste des fichiers, ordre de lecture), nav.xhtml, les chapitres en XHTML, les styles CSS et les images. | `structure` |
| 7 | Dessine direct ce qui change dans nos outils : les factures passent de Word à un logiciel dédié, le suivi des heures sur tableur est gardé mais partagé en ligne, la messagerie reste la même, on ajoute un agenda commun, et on arrête le fax. | `matrice` |
| 8 | Dessine direct un schéma pour le README : un script surveille un dossier de photos, lit la date dans chaque fichier, range la photo par année et par mois, met les doublons de côté, et écrit un rapport à la fin. | `workflow`, `{readme}` |
| 9 | Dessine direct un schéma pour ma présentation de lundi : le site et l'appli de la boutique appellent une API, qui lit le catalogue et les commandes dans deux bases, envoie les paiements à la banque, et met des tâches dans une file. Un worker les prend pour faire les factures PDF, envoyer les e-mails et prévenir le transporteur. | `architecture`, `{diapo}` |
| 10 | Dessine direct l'archi de notre outil de tickets, aux couleurs de la boîte : notre couleur principale est l'indigo #4f46e5. Un portail web et une boîte mail alimentent l'API, qui écrit dans une base MariaDB et range les pièces jointes dans un stockage S3. Un robot à base d'IA lit les nouveaux tickets dans la base et propose une réponse. | `architecture`, palette écartée et dite (indigo trop proche du violet des données) ou gardée sans `ATTENTION` |
| 11 | Fais-moi le schéma du planning de la cuisine : démolition semaine 1, électricité semaines 2 et 3, plomberie semaine 3, carrelage semaine 4, meubles semaines 5 et 6. | aucun type : le dit, propose, attend |
| 12 | Fais-moi un schéma de l'équipe : Léa dirige. Sous elle, Karim à la technique avec deux développeurs, et Inès au produit avec une designer et un rédacteur. | aucun type : le dit, propose, attend |
