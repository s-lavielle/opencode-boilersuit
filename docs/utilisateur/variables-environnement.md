# Variables d'environnement

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Première rédaction : 2026-12-20.

## Ce que cette page couvre

Uniquement **ce que vous configurez** : les jetons et clés que le socle
et les modules actifs attendent de vous. Chaque famille de secrets vit
dans un fichier `.env` déposé sur l'hôte, dans `~/.config/opencode/`,
au format `NOM=valeur`, une ligne par variable :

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
l'activation (`boilersuit module enable <projet> <module>`). Un fichier
manquant n'empêche pas l'activation — les commandes de consultation
fonctionnent — mais le MCP du module reste inutilisable.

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

## Collision de nom : remapper une valeur

Le nom d'une variable n'est pas gravé dans le fonctionnement de
l'outil : c'est une **liaison** entre le fichier hôte (où vous écrivez
la valeur) et le `mcp.jsonc` du module (qui la lit par `{env:NOM}`).
Deux cas courants se règlent de la même façon :

- **votre valeur existe déjà, sous un autre nom** que celui du tableau
  ci-dessus (secret géré ailleurs, variable d'un autre outil) ;
- **le nom attendu est déjà pris** par un autre usage, avec une autre
  valeur.

**La voie simple** : écrire la valeur sous le nom attendu dans le
fichier hôte du module. Le fichier est une simple liste `NOM=valeur` :
rien d'autre n'a besoin de porter ce nom, et votre outil garde le sien
sans conflit — chaque fichier hôte a son propre espace de noms.

**Remapper le nom lu par le module** — quand vous tenez à votre nom ou
que l'autre usage ne doit pas bouger :

1. dans le `mcp.jsonc` du module
   (`modules/<auteur>/<bibliotheque>/mcp.jsonc`), remplacer
   `{env:NOM_DU_MODULE}` par `{env:VOTRE_NOM}` ;
2. écrire `VOTRE_NOM=valeur` dans le fichier hôte du module ;
3. aligner `requires.env` du `module.yaml` du module, pour que
   `diagnose` vérifie le bon nom ;
4. régénérer la configuration et redémarrer :
   `./boilersuit module generate <projet>` puis
   `./boilersuit restart <projet>`.

Ces fichiers vivent dans le checkout de l'outil : la modification est
locale, à rejouer si le module est mis à jour. Pour un remappage
durable et automatisé (plusieurs projets, génération de config), le
point d'accroche est le crochet `config.d/hooks/post-sync`
([README](../../README.md) § Coutures d'extension).

À connaître quand une même clé arrive de plusieurs sources : dans un
conteneur, `environment:` **écrase** `env_file:` pour une même variable,
et parmi les fichiers `env_file` le dernier déclaré l'emporte. Deux
fichiers qui portent la même clé, c'est donc une valeur qui en cache
l'autre — d'où l'intérêt des noms par module.

## Pour aller plus loin

- Piloter ses instances : [projets.md](projets.md).
- Quand ça ne va pas : [depannage.md](depannage.md).
