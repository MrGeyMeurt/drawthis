# drawthis

Un plugin Claude Code qui transforme une demande en schéma au style dessiné à la main : un seul PNG,
que tu peux retoucher ou faire mettre à jour.

![Utiliser drawthis : demande, préparation par l'IA, validation, schéma PNG, puis retouche ou mise à jour](docs/diagrams/drawthis-deroule.png)

## Installation

Dans Claude Code :

```
/plugin marketplace add MrGeyMeurt/drawthis
/plugin install drawthis@drawthis
```

Rien d'autre à installer si tu as Python 3 et Chrome, Edge, Chromium ou Brave (pas Safari ni Firefox).
Le rendu a besoin d'Internet.

Avec un autre agent (Codex, Cursor, Gemini CLI…) : `npx skills add MrGeyMeurt/drawthis`. Surtout testé avec Claude Code.

<details>
<summary>Recevoir les mises à jour</summary>

Dans `/plugin`, onglet **Marketplaces**, `drawthis`, choisis **Enable auto-update**. Ou à la main :

```
/plugin marketplace update drawthis
/reload-plugins
```

</details>

## Utilisation

Demande avec tes mots, ou tape `/drawthis` :

| Tu veux | Demande |
|---|---|
| Voir un projet | « dessine l'archi de ce projet » |
| Savoir quoi montrer | « quels schémas seraient utiles ici ? » |
| Cadrer une idée avant de coder | « planifions la feature X avec un workflow » |
| Mettre à jour | « mets à jour le schéma stockage : ajoute le NAS » |
| Un format précis | « pour une diapo », « pour un README », « pour un document A4 » |
| Un autre style | « aux couleurs du projet », « en classique », « en anglais » |

Le PNG arrive dans `docs/diagrams/`. Ouvre-le sur [excalidraw.com](https://excalidraw.com) pour le retoucher
toi-même. Il contient sa source : ne le compresse pas si tu veux pouvoir le mettre à jour, et demande
« sans données intégrées » pour le publier sans elle.

## Exemples

| Architecture | Infra |
|---|---|
| <img src="docs/diagrams/exemple-architecture.png" alt="Un site et une appli appellent une API, qui écrit dans une base et une file" width="400"> | <img src="docs/diagrams/exemple-infra.png" alt="Un PC, une box, un serveur et un NAS, avec leurs liens LAN et VPN" width="400"> |
| **Séquence** | **Cycle de vie** |
| <img src="docs/diagrams/exemple-sequence.png" alt="Un utilisateur demande un lien de connexion, l'API garde un jeton et envoie l'e-mail" width="400"> | <img src="docs/diagrams/exemple-cycle.png" alt="Une commande passe de brouillon à livrée, avec une attente et une annulation" width="400"> |

Et aussi : workflow (le schéma du haut), matrice actuel → cible, structure.

## Si ça coince

Le message d'erreur dit quoi faire, et Claude s'en occupe. S'il demande à lancer le rendu hors sandbox,
accepte : le rendu ouvre un navigateur sur ton ordinateur.

<details>
<summary>Ne plus avoir à autoriser chaque rendu</summary>

Ajoute `"Bash(python3 */drawthis/scripts/render.py *)"` à `permissions.allow` dans `~/.claude/settings.json`.
La description d'un schéma est du texte, jamais exécuté. Mais un générateur Python (placement à la main), écrit
par Claude, s'exécutera alors hors sandbox sans que tu l'aies relu.

</details>

## Contribuer

Voir [`CONTRIBUTING.md`](CONTRIBUTING.md). Licence [MIT](LICENSE).
