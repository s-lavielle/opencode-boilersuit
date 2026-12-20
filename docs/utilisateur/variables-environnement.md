# Variables d'environnement

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Première rédaction : 2026-12-20.

## Ce que vous configurez, ce que l'outil génère

Deux familles, deux comportements :

- **ce que vous configurez** — les jetons et clés des fournisseurs de
  modèles et des modules : un fichier `.env` par famille, déposé sur
  l'hôte. Cette page les liste ;
- **ce que l'outil génère** — le fichier d'environnement de chaque
  instance (`.env.d/<instance>.env` : port, `HOME`, sockets,
  `OPENCODE_PASSWORD`…) : jamais saisi à la main. Voir
  [README](../../README.md) § Instances.

Un fichier de jeton se crée ainsi, dans `~/.config/opencode/` :

```bash
mkdir -p ~/.config/opencode
printf 'NOM_DE_VARIABLE=%s\n' 'votre-valeur' > ~/.config/opencode/<fichier>.env
chmod 600 ~/.config/opencode/*.env
```

Trois règles, toujours :

- ces fichiers ne sont **jamais** versionnés et ne s'affichent pas
  (`cat`, captures d'écran) : ce sont des secrets ;
- `chmod 600` : lisibles par vous seul ;
- après une modification : `./boilersuit restart <projet>` — le fichier
  est injecté au démarrage du conteneur.

## Fournisseurs de modèles (socle)

Deux fichiers **obligatoires**, à créer avant le premier démarrage. La
procédure complète (commandes, renoncer à un fournisseur) reste dans
[INSTALL.md](../../INSTALL.md) § 1.3 :

| Fichier | Variable | Rôle |
|---|---|---|
| `~/.config/opencode/mimo-token-plan.env` | `MIMO_API_KEY` | clé API MiMo (Token Plan Xiaomi) — modèle par défaut |
| `~/.config/opencode/ovh-ai-endpoints.env` | `OVH_AI_ENDPOINTS_ACCESS_TOKEN` | clé API OVHcloud AI Endpoints |

## Jetons des modules

Chaque module qui a besoin d'un jeton déclare son fichier hôte : le
prérequis est vérifié par `boilersuit diagnose <projet>` et signalé à
l'activation (`boilersuit module enable`). Un fichier manquant n'empêche
pas l'activation — les commandes de consultation fonctionnent — mais le
MCP du module reste inutilisable.

| Module | Fichier | Variable(s) | Rôle |
|---|---|---|---|
| `zereight/mcp-gitlab` | `~/.config/opencode/zereight.gitlab-mcp.env` | `MCP_GITLAB_TOKEN` | token d'accès personnel GitLab (scope `api`) |
| `github/github-mcp-server` | `~/.config/opencode/github.github-mcp.env` | `MCP_GITHUB_TOKEN` | token d'accès personnel GitHub |
| `penpot/penpot` | `~/.config/opencode/penpot.penpot-mcp.env` | `PENPOT_MCP_KEY` | clé du MCP distant Penpot |
| `s-lavielle/skill-distiller` | `~/.config/opencode/s-lavielle.skill-distiller-mcp.env` | `SKILL_DISTILLER_MCP_TOKEN` | jeton Bearer du sidecar skill-distiller (sans lui : service ouvert en boucle locale) |
| `florianbuetow/imap-mini-mcp` | `~/.config/opencode/florianbuetow.mailmini-mcp.env` | `IMAP_HOST`, `IMAP_USER`, `IMAP_PASS` | identifiants IMAP |
| `zedong-peng/imap-draft-mcp` | `~/.config/opencode/zedong-peng.imap-mcp.env` | `EMAIL_CREDENTIALS` | identifiants IMAP, forme `adresse:mot-de-passe[:hôte-imap[:port]]` |

Exemple — le jeton GitLab :

```bash
printf 'MCP_GITLAB_TOKEN=%s\n' 'votre-token' > ~/.config/opencode/zereight.gitlab-mcp.env
chmod 600 ~/.config/opencode/*.env
```

Précisions :

- vous ne déclarez que le nom ci-dessus : le mapping vers les noms des
  MCP officiels (`GITLAB_PERSONAL_ACCESS_TOKEN`,
  `GITHUB_PERSONAL_ACCESS_TOKEN`) est automatique ;
- l'obtention d'un jeton relève de la forge ou du service concerné
  (GitLab, GitHub, Penpot, votre serveur mail) ;
- `mareurs/thunderbird-mcp` n'a pas de variable : ses prérequis sont des
  fichiers hôtes (`~/thunderbird-mcp`, `~/.thunderbird-mcp-auth`).

## Affichage des navigateurs (Playwright)

Le module `microsoft/playwright-mcp` ouvre Chromium à l'écran : il
reçoit `DISPLAY` et `XAUTHORITY` depuis votre session graphique, que le
lanceur transmet au conteneur. **Rien à configurer** en usage normal ;
depuis une session sans affichage (SSH sans X11), aucun navigateur ne
peut s'ouvrir.

## Ce que vous ne configurez pas

- **`.env.d/<instance>.env`** — généré par `boilersuit start`, réécrit à
  chaque commande : port, `HOME`, chemins des sockets,
  `OPENCODE_PASSWORD`. Seule exception, les surcharges
  `APP_SERVICE` / `APP_USER` (nom du service et utilisateur du conteneur
  applicatif) y sont préservées à la réécriture — voir
  [projets.md](projets.md).
- **Variables de développement** (`OPENCODE_PROJECT_RUNTIME`,
  `OPENCODE_TOOLS_MOUNTS`, `NO_COLOR`, `STRICT_TESTS`…) : hors usage
  courant, voir [INSTALL-dev.md](../../INSTALL-dev.md).

## Pour aller plus loin

- Piloter ses instances : [projets.md](projets.md).
- Quand ça ne va pas : [depannage.md](depannage.md).
