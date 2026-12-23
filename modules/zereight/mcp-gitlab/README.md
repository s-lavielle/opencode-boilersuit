# Module `gitlab` — forge GitLab (tickets, MR, CI)

Élément **optionnel** — activé/désactivé à la demande. MCP GitLab :
serveur tiers [`@zereight/mcp-gitlab`](https://www.npmjs.com/package/@zereight/mcp-gitlab),
plus complet que le MCP natif. Il parle directement à l'API REST v4 avec
un PAT (scope `api`) : merge requests et diffs, jobs et logs de
pipelines, issues, wiki, releases, GraphQL…

## Activation

```bash
./boilersuit module enable <projet> gitlab --cascade
./boilersuit build <projet> && ./boilersuit restart <projet>
```

`--cascade` active aussi les fragments de settings (`git-base`,
`git-tags`). Déclarer ensuite le dépôt dans les settings du projet — **la
source de vérité** est
`opencode-home/<instance>/.config/opencode/project-settings.yaml` ; sa
copie `agent/settings/project-settings.yaml` est régénérée à chaque
resynchronisation (`start`/`restart`) et ne doit jamais être éditée :

```yaml
repository:
  gitlab:
    url: "https://gitlab.exemple.net/groupe/projet"
    project_id: "42"
```

## Instance GitLab

L'URL de l'API est écrite dans `modules/zereight/mcp-gitlab/mcp.jsonc`
(`GITLAB_API_URL`, instance `gitlab.makina-corpus.net` par défaut),
recopiée dans la configuration résolue de l'instance (couche « modules »
de l'artefact `opencode.jsonc`). Pour une autre instance, l'adapter dans
le module puis régénérer la configuration de l'instance
(`./boilersuit module generate <projet>`) et `restart`.

## Jeton

PAT **legacy**, scope **`api`** seul : il couvre l'API REST
(lecture/écriture) **et** le Git-over-HTTP pull/push, que
`bin/askpass.sh` utilise avec ce même jeton comme mot de passe git — ni
`read_user`, ni `write_repository` ne s'ajoute. Le jeton fine-grained est
déconseillé ici (couverture partielle de l'API, périmètre figé à la
création) sauf si l'instance l'impose. La création pas à pas est dans le
guide [docs/utilisateur/module-gitlab.md](../../docs/utilisateur/module-gitlab.md).

Dépôt du jeton dans `~/.config/opencode/zereight.gitlab-mcp.env` :

```bash
printf 'MCP_GITLAB_TOKEN=%s\n' 'glpat-…' > ~/.config/opencode/zereight.gitlab-mcp.env
chmod 600 ~/.config/opencode/zereight.gitlab-mcp.env
```

> **Migration (2026-12-18)** : ce fichier s'appelait auparavant
> `gitlab-mcp.env` ; un fichier existant se **renomme** plutôt que de se
> recréer.

⚠️ Fichier secret : ne jamais le versionner ni en afficher le contenu.

Le fichier est lu à la **création du conteneur** : après écriture ou
renouvellement du jeton, `./boilersuit restart <projet>` (à défaut
`stop` puis `start`).

Vérifier le jeton :

```bash
source ~/.config/opencode/zereight.gitlab-mcp.env
curl -s -o /dev/null -w '%{http_code}\n' \
  https://gitlab.makina-corpus.net/api/v4/user \
  -H "Authorization: Bearer $MCP_GITLAB_TOKEN"
```

`200` : jeton accepté. `401` : jeton invalide ou expiré — le renouveler
(guide utilisateur).

## Vérification

```bash
./boilersuit diagnose <projet>
```

Le diagnostic vérifie la présence du jeton dans le conteneur et le teste
contre l'API (`check.sh`).

## Dépannage

`MCP GitLab n'est pas connecté` : jeton absent ou expiré, ou image non
reconstruite — `./boilersuit diagnose <projet>`, puis `build` +
`restart`.

Le diagnostic distingue deux cas (détails dans le
[guide utilisateur](../../docs/utilisateur/module-gitlab.md)) :

- `PROBLEME variable MCP_GITLAB_TOKEN absente du conteneur` : fichier
  `zereight.gitlab-mcp.env` absent, ou conteneur non recréé depuis son écriture ;
- `PROBLEME jeton GitLab refusé par l'API (HTTP 401)` : jeton expiré,
  révoqué ou mal copié — le renouveler.

## Désactivation

```bash
./boilersuit module disable <projet> gitlab
./boilersuit restart <projet>
```

Le fichier `zereight.gitlab-mcp.env` peut alors être supprimé.

## Règles de session

`rules/usage.md` (choix de l'outil) et `rules/session-gitlab.md`
(ouverture de session : question du ticket, suivi d'avancement).
