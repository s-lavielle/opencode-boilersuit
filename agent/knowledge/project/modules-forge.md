# Modules de forge (gitlab, github)

> Première rédaction : 2026-11-20 (création du module github/github-mcp-server).
> Concerne `modules/zereight/mcp-gitlab/`, `modules/github/github-mcp-server/`, les fragments
> `git-base`/`github-base`/`git-tags`, et le plugin `session-status-to-title`.

Les projets gérés sont hébergés sur une forge : GitLab ou GitHub. Les
**modules de forge** (`modules/zereight/mcp-gitlab/`, `modules/github/github-mcp-server/`) donnent à la
session les tickets, discussions et revues de la forge du projet. Ils
sont **conçus symétriques** : mêmes pièces, même déroulé de session,
vocabulaire adapté (ticket/issue, MR/PR).

## Pièces d'un module de forge

| Pièce | Rôle |
|---|---|
| `module.yaml` | métadonnées ; dépend des fragments `github-base`/`git-base` et `git-tags` |
| `mcp.jsonc` | serveur MCP et injection du jeton (`{env:MCP_*_TOKEN}`) |
| `compose.yaml` | fragment Compose : fichier d'env hôte (`required: false`) |
| `image/install.sh` | binaire installé au build, version + SHA256 épinglés |
| `check.sh` | diagnostic : présence du jeton, test contre l'API |
| `rules/usage.md` | choix de l'outil (le MCP répond de la forge) |
| `rules/session-<forge>.md` | règle d'ouverture de session (voir ci-dessous) |
| `guide-mcp.md` | (optionnel) **définition** du serveur MCP portée par le module : son contenu **remplace** le texte de présentation du serveur dans les blocs `<mcp_instructions>` ; un fichier réduit à du frontmatter (contenu vide) la **supprime**. Convention lue par `profile_config/sync.py` (clé `guidance` du `data.json`), appliquée par le plugin `profiles`. Règle d'or : une définition n'embarque **jamais** de règle de session — les règles vivent dans `rules/` (chargées avec le profil) et le détail dans un skill à la demande (ex. `github-requetage`) |

## Déroulé de session commun (`rules/session-*.md`)

1. **Condition** : dépôt déclaré dans `project-settings.yaml`
   (`repository.gitlab.url` / `repository.github.url`) **et** MCP actif.
2. **Question d'ouverture** (une fois) : « Cette session est-elle liée à
   un ticket ? » — numéro, ou « pas de ticket ».
3. **Avec un ticket** : lecture du ticket, renommage de la session
   « #numéro — titre », rechargement du contexte sauvegardé
   `agent/context/<numéro>.md` s'il existe.
4. **Suivi d'avancement** : si `tickets.labels` est déclaré (fragment
   `git-tags`), transitions de label proposées aux moments clés,
   jamais appliquées sans accord.

## Choix de conception

- **MCP officiel GitHub** (`github/github-mcp-server`) : maintenu en
  amont et le plus complet (issues, PR, dépôts, actions, code scanning,
  notifications, projects, gists, discussions). Le MCP GitLab reste un
  MCP tiers (`@zereight/mcp-gitlab`) — il n'y a pas d'officiel équivalent
  côté GitLab auto-hébergé.
- **Périmètre complet** (`--toolsets all`) : validé explicitement pour
  le module github/github-mcp-server ; restreindre les toolsets allégerait le contexte de
  session au prix d'outils manquants.
- **Binaire épinglé au build** (pattern `mail-imap`) : version et
  empreinte SHA256 (celle du fichier de checksums de la release) dans
  `image/install.sh`, toute mise à jour passe par un commit.
- **Jetons en fichiers hôtes** (`~/.config/opencode/<forge>-mcp.env`,
  `MCP_*_TOKEN`) : jamais versionnés, testés par `check.sh`.

## Plugin `session-status-to-title` — multi-fournisseur (2026-11-20)

Le plugin `plugins/session-status-to-title/` est un **plugin cœur** (installé sur
toute instance, comme `profiles`) et **multi-fournisseur** : il couvre
GitLab et GitHub par adaptateurs (contexte `repository.gitlab` /
`repository.github`, API, jetons, libellés), avec sélection déterministe
(gitlab puis github) quand les deux forges sont déclarées. Il porte le
rappel mécanique de la question d'ouverture, le renommage de session
(`set_session_title`, titre récupéré via l'API) et le rappel de périmètre.
Le cycle de vie du titre (composition, garde anti-écrasement, checkmark de
fin de sujet) vit dans `titres-session.md`.

**Pourquoi un plugin cœur** (et non un plugin de module) : un seul
fichier, aucune copie entre les modules gitlab et github, aucun
changement du modèle de modules. Les plugins sont hors du graphe de
dépendances — ce placement ne pose rien à défaire le jour où les
compétences arrivent (`systeme-dependances.md`) ; le code est déjà un
consommateur « lire le ticket de la session », réutilisable tel quel
via la compétence `forge`. Le coût : un plugin inactif (auto-gaté par
le contexte et les MCP) et l'outil `set_session_title` présents sur les
instances sans forge.

La règle `session-*.md` reste la source de vérité du texte de la
question ; les deux règles doivent rester alignées.

## Installation et usage

Procédure complète : `modules/zereight/mcp-gitlab/README.md` et
`modules/github/github-mcp-server/README.md` —
activation avec `--cascade`, déclaration du dépôt, jeton, build,
diagnostic, mise à jour, GitHub Enterprise. Ne pas dupliquer ici.
