# Module gitlab — le jeton d'accès

> Public : **utilisateurs** d'opencode-boilersuit dont le projet active
> le module zereight/mcp-gitlab (tickets, MR, discussions). Référence technique du
> module : [modules/zereight/mcp-gitlab/README.md](../../modules/zereight/mcp-gitlab/README.md).

Le module parle à la forge GitLab **en votre nom**, avec un jeton
d'accès personnel (PAT) : c'est lui qui autorise la lecture et la
création de tickets, MR et commentaires. Le jeton vit dans un fichier de
votre poste — jamais dans le projet, jamais versionné.

## Créer le jeton

1. Connectez-vous à la forge (`https://gitlab.makina-corpus.net`).
2. Avatar en haut à droite → **Edit profile** → **Access tokens**.
   URL directe selon la version de GitLab :
   `…/-/user_settings/personal_access_tokens` (GitLab ≥ 16),
   `…/-/profile/personal_access_tokens` (versions plus anciennes).
3. **Generate token** → choisissez **Legacy token** (voir ci-dessous).
4. Remplissez :
   - *Token name* : `opencode-mcp` (libre) ;
   - *Expiration date* : jusqu'à 365 jours — GitLab envoie un mail de
     rappel avant l'échéance ;
   - **Scopes : cochez `api`, et lui seul.**
5. **Generate token**, puis copiez la valeur affichée **immédiatement** :
   elle n'est visible qu'une seule fois.

### Legacy ou fine-grained ?

Prenez le **legacy**. Le jeton « fine-grained » (permissions accordées
ressource par ressource) existe, mais il est mal adapté ici :

- sa couverture de l'API est incomplète : certaines actions de l'API
  REST n'atteignent aucune permission fine-grained ;
- un oubli de permission n'est pas réparable : le périmètre d'un jeton
  fine-grained est figé à la création — il faut jeter le jeton et le
  recréer ;
- il n'est disponible que sur les GitLab récents (≥ 19.2).

Ne le choisissez que si votre instance **impose** les jetons fine-grained
(le legacy est alors refusé à la création).

### Quels droits ?

Le scope **`api`** seul suffit, et il est nécessaire :

- il couvre la lecture **et** l'écriture de l'API (issues, MR, projets…) ;
- il couvre aussi git en pull/push par HTTPS : les opérations git de
  l'outil utilisent le jeton comme mot de passe. Inutile d'ajouter
  `read_user` ou `write_repository` — `api` les inclut.

Les autres scopes (`ai_features`, `create_runner`, `k8s_proxy`,
registres…) ne servent pas.

## Poser le jeton sur le poste

Dans le compte qui lance opencode-boilersuit, créez le fichier
`~/.config/opencode/zereight.gitlab-mcp.env` :

```bash
printf 'MCP_GITLAB_TOKEN=%s\n' 'glpat-…' > ~/.config/opencode/zereight.gitlab-mcp.env
chmod 600 ~/.config/opencode/zereight.gitlab-mcp.env
```

⚠️ Fichier secret : ne le versionnez pas, n'en affichez pas le contenu.

Puis **redémarrez le projet** : le fichier est lu à la création du
conteneur, un changement non suivi d'un redémarrage n'est pas pris en
compte.

```bash
./boilersuit restart <projet>
```

## Vérifier

```bash
./boilersuit diagnose <projet>
```

La ligne attendue : `[OK] Vérifications spécifiques (gitlab) : OK`.

## Renouveler un jeton

Un jeton expire (365 jours par défaut) ou peut être révoqué. Le
renouvellement est une **nouvelle création** : reprenez la procédure
ci-dessus, remplacez la valeur dans
`~/.config/opencode/zereight.gitlab-mcp.env`, puis redémarrez le projet.

## Dépannage

| Message du diagnostic | Cause | Correctif |
|---|---|---|
| `PROBLEME variable MCP_GITLAB_TOKEN absente du conteneur` | fichier `zereight.gitlab-mcp.env` absent, ou conteneur non recréé depuis son écriture | vérifier le chemin du fichier, puis `restart` (à défaut `stop` puis `start`) |
| `PROBLEME jeton GitLab refusé par l'API (HTTP 401)` | jeton expiré, révoqué ou mal copié | vérifier la valeur (ni espace, ni ancienne ligne `MCP_GITLAB_TOKEN` en double), sinon renouveler |
| `MCP zereight/mcp-gitlab connecté` mais appels en échec | la connexion du MCP n'authentifie pas le jeton | c'est le diagnostic qui le teste : suivre les lignes ci-dessus |
