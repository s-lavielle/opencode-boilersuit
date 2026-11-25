# Module `gitlab` — forge GitLab (tickets, MR, CI)

Élément **optionnel** — activé/désactivé à la demande. MCP GitLab :
serveur tiers [`@zereight/mcp-gitlab`](https://www.npmjs.com/package/@zereight/mcp-gitlab),
plus complet que le MCP natif. Il parle directement à l'API REST v4 avec
un PAT (scope `api`) : merge requests et diffs, jobs et logs de
pipelines, issues, wiki, releases, GraphQL…

## Activation

```bash
./boilersuit asset enable <projet> gitlab --type module --cascade
./boilersuit build <projet> && ./boilersuit restart <projet>
```

`--cascade` active aussi les fragments de settings (`git-base`,
`git-tags`). Déclarer ensuite le dépôt dans les settings du projet — **la
source de vérité** est
`opencode-home/<instance>/.config/opencode/project-settings.yaml` ; sa
copie `agent/settings/project-settings.yaml` est régénérée à chaque
synchro et ne doit jamais être éditée :

```yaml
repository:
  gitlab:
    url: "https://gitlab.exemple.net/groupe/projet"
    project_id: "42"
```

## Instance GitLab

L'URL de l'API est écrite dans `modules/gitlab/mcp.jsonc`
(`GITLAB_API_URL`, instance `gitlab.makina-corpus.net` par défaut),
recopiée dans la région générée `// BEGIN modules` de
`config/opencode.jsonc`. Pour une autre instance, l'adapter dans le
module puis régénérer la configuration de l'instance
(`./boilersuit asset generate <projet>` ou `sync`) et `restart`.

## Jeton

Créer le jeton sur GitLab : avatar → Edit profile → Access tokens → Add
new token, scope `api`, puis le stocker dans
`~/.config/opencode/gitlab-mcp.env` :

```bash
printf 'MCP_GITLAB_TOKEN=%s\n' 'glpat-…' > ~/.config/opencode/gitlab-mcp.env
chmod 600 ~/.config/opencode/gitlab-mcp.env
```

⚠️ Fichier secret : ne jamais le versionner ni en afficher le contenu.

Vérifier le jeton :

```bash
source ~/.config/opencode/gitlab-mcp.env
curl -s -o /dev/null -w '%{http_code}\n' \
  https://gitlab.makina-corpus.net/api/v4/user \
  -H "Authorization: Bearer $MCP_GITLAB_TOKEN"
```

`200` : jeton accepté. `401` : jeton invalide ou expiré.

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

## Désactivation

```bash
./boilersuit asset disable <projet> gitlab --type module
./boilersuit restart <projet>
```

Le fichier `gitlab-mcp.env` peut alors être supprimé.

## Règles de session

`rules/usage.md` (choix de l'outil) et `rules/session-gitlab.md`
(ouverture de session : question du ticket, suivi d'avancement).
