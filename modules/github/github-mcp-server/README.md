# Module `github` — forge GitHub (issues, PR, actions…)

Élément **optionnel** — activé/désactivé à la demande. MCP GitHub : le
[GitHub MCP Server officiel](https://github.com/github/github-mcp-server),
un binaire statique Go qui parle directement aux API REST et GraphQL. Le
périmètre du module est complet (`--toolsets all`) : issues, pull
requests, dépôts, actions, code scanning, notifications, projects,
gists, discussions…

## Activation

```bash
./boilersuit module enable <projet> github --cascade
./boilersuit build <projet> && ./boilersuit restart <projet>
```

`--cascade` active aussi les fragments de settings `github-base`
(`repository.github`) et `git-tags` (`tickets.labels`). Déclarer ensuite
le dépôt dans les settings du projet — **la source de vérité** est
`opencode-home/<instance>/.config/opencode/project-settings.yaml` ; sa
copie `agent/settings/project-settings.yaml` est régénérée à chaque
resynchronisation (`start`/`restart`) et ne doit jamais être éditée :

```yaml
repository:
  github:
    url: "https://github.com/compte/projet"   # obligatoire
    repo: "compte/projet"                     # recommandé (owner/repo)
```

## Jeton GitHub

Créer un PAT GitHub (avatar → Settings → Developer settings → Personal
access tokens), avec les scopes selon les outils voulus — pour le
périmètre complet : `repo`, `workflow`, `read:org`, `project`, `gist`,
`notifications`, `read:user` — puis le stocker dans
`~/.config/opencode/github.github-mcp.env` :

```bash
printf 'MCP_GITHUB_TOKEN=%s\n' 'votre-pat' > ~/.config/opencode/github.github-mcp.env
chmod 600 ~/.config/opencode/github.github-mcp.env
```

> **Migration (2026-12-18)** : ce fichier s'appelait auparavant
> `github-mcp.env` ; un fichier existant se **renomme** plutôt que de se
> recréer.

⚠️ Fichier secret : ne jamais le versionner ni en afficher le contenu.

## Vérification

```bash
./boilersuit diagnose <projet>
```

Le diagnostic vérifie la présence de `MCP_GITHUB_TOKEN` dans le
conteneur et teste le jeton contre l'API REST GitHub (`check.sh`).

## GitHub Enterprise Server / ghe.com

Ajouter `--gh-host <url>` (ou la variable `GITHUB_HOST`) à la commande
du serveur dans `modules/github/github-mcp-server/mcp.jsonc`, puis `restart` l'instance.

## Désactivation

```bash
./boilersuit module disable <projet> github
./boilersuit restart <projet>
```

Le fichier `github.github-mcp.env` peut alors être supprimé.

## Binaire et version épinglée

Installé **automatiquement** dans l'image au build
(`image/install.sh`, release + SHA256 épinglés) — aucune action
requise. Mise à jour de la version épinglée :
[INSTALL-dev.md](../../INSTALL-dev.md).

## Règles de session

`rules/usage.md` (choix de l'outil) et `rules/session-github.md`
(ouverture de session : question du ticket, suivi d'avancement).
