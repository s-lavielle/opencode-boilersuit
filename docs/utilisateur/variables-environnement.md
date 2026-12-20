# Variables d'environnement

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Première rédaction : 2026-12-20.

## Ce que cette page couvre

Uniquement **ce que vous configurez** : les jetons et clés que le socle
et les modules actifs attendent de vous.

L'usage proposé est **un seul fichier de variables**, au format
`NOM=valeur`, une ligne par variable. Emplacement libre ; par défaut
`~/.config/opencode/opencode.env` :

```bash
mkdir -p ~/.config/opencode
$EDITOR ~/.config/opencode/opencode.env
chmod 600 ~/.config/opencode/opencode.env
```

Trois règles, toujours :

- ce fichier n'est **jamais** versionné et ne s'affiche pas (`cat`,
  captures d'écran) : ce sont des secrets ;
- `chmod 600` : lisible par vous seul ;
- après une modification : `./boilersuit restart <projet>` — les
  variables sont injectées au démarrage du conteneur.

## Le pont vers les chemins attendus

Le socle lit des chemins fixes : un fichier par famille, sous
`~/.config/opencode/` (deux pour les fournisseurs de modèles, un par
module). Pour que le fichier unique les serve tous, chacun de ces
chemins devient un **lien symbolique** vers lui :

```bash
cd ~/.config/opencode
ln -sf opencode.env mimo-token-plan.env
ln -sf opencode.env ovh-ai-endpoints.env
# puis un lien par module utilisé :
ln -sf opencode.env zereight.gitlab-mcp.env
ln -sf opencode.env github.github-mcp.env
ln -sf opencode.env penpot.penpot-mcp.env
ln -sf opencode.env s-lavielle.skill-distiller-mcp.env
ln -sf opencode.env florianbuetow.mailmini-mcp.env
ln -sf opencode.env zedong-peng.imap-mcp.env
```

- les deux liens de fournisseurs sont **obligatoires** (le démarrage les
  exige) ; les liens de modules ne sont nécessaires que pour les modules
  activés ;
- `boilersuit diagnose <projet>` vérifie la présence de ces chemins :
  un lien y suffit. Un nouveau module qui réclame un fichier ? Un lien
  de plus — `diagnose` le signale ;
- si vous avez déjà créé les fichiers à l'installation
  ([INSTALL.md](../../INSTALL.md) § 1.3), regroupez leurs lignes dans le
  fichier unique et remplacez-les par des liens ;
- variante : préférez-vous garder un fichier réel par famille ? Cela
  marche tout autant — les chemins sont lus un par un, la répartition du
  contenu est libre. À garder pour le sidecar de `skill-distiller`, qui
  reçoit son fichier tel quel : en pointant vers le fichier unique, il
  recevrait tous les secrets.

## Les variables à déclarer

### Fournisseurs de modèles — obligatoire

| Variable | Rôle |
|---|---|
| `MIMO_API_KEY` | clé API MiMo (Token Plan Xiaomi) — modèle par défaut |
| `OVH_AI_ENDPOINTS_ACCESS_TOKEN` | clé API OVHcloud AI Endpoints |

L'obtention des clés et le renoncement à un fournisseur restent dans
[INSTALL.md](../../INSTALL.md) § 1.3.

### Modules — selon les modules activés

| Module | Variable(s) | Rôle |
|---|---|---|
| `zereight/mcp-gitlab` | `MCP_GITLAB_TOKEN` | token d'accès personnel GitLab (scope `api`) |
| `github/github-mcp-server` | `MCP_GITHUB_TOKEN` | token d'accès personnel GitHub |
| `penpot/penpot` | `PENPOT_MCP_KEY` | clé du MCP distant Penpot |
| `s-lavielle/skill-distiller` | `SKILL_DISTILLER_MCP_TOKEN` | jeton Bearer du sidecar skill-distiller (sans lui : service ouvert en boucle locale) |
| `florianbuetow/imap-mini-mcp` | `IMAP_HOST`, `IMAP_USER`, `IMAP_PASS` | identifiants IMAP |
| `zedong-peng/imap-draft-mcp` | `EMAIL_CREDENTIALS` | identifiants IMAP, forme `adresse:mot-de-passe[:hôte-imap[:port]]` |

Le fichier unique rassemble donc, par exemple :

```bash
# ~/.config/opencode/opencode.env
MIMO_API_KEY=…
OVH_AI_ENDPOINTS_ACCESS_TOKEN=…
MCP_GITLAB_TOKEN=…
```

Précisions :

- vous ne déclarez que les noms ci-dessus : le mapping vers les noms des
  MCP officiels (`GITLAB_PERSONAL_ACCESS_TOKEN`,
  `GITHUB_PERSONAL_ACCESS_TOKEN`) est automatique ;
- les prérequis sont vérifiés par `boilersuit diagnose <projet>` et
  signalés à l'activation (`boilersuit module enable <projet> <module>`)
  — une variable manquante n'empêche pas l'activation, mais le MCP reste
  inutilisable ;
- l'obtention d'un jeton relève de la forge ou du service concerné
  (GitLab, GitHub, Penpot, votre serveur mail) ;
- `mareurs/thunderbird-mcp` n'a pas de variable : ses prérequis sont des
  fichiers hôtes (`~/thunderbird-mcp`, `~/.thunderbird-mcp-auth`).

## Collision de nom : remapper une valeur

Le nom d'une variable n'est pas gravé dans le fonctionnement de
l'outil : c'est une **liaison** entre votre fichier (où vous écrivez la
valeur) et le `mcp.jsonc` du module (qui la lit par `{env:NOM}`). Deux
cas courants se règlent de la même façon :

- **votre valeur existe déjà, sous un autre nom** que ceux du tableau
  ci-dessus (secret géré ailleurs, variable d'un autre outil) ;
- **le nom attendu est déjà pris** par un autre usage, avec une autre
  valeur.

**La voie simple** : écrire la valeur sous le nom attendu dans le
fichier unique. Rien d'autre n'a besoin de porter ce nom, et votre
outil garde le sien sans conflit — dans le fichier, les noms sont
uniques.

**Remapper le nom lu par le module** — quand vous tenez à votre nom ou
que l'autre usage ne doit pas bouger :

1. dans le `mcp.jsonc` du module
   (`modules/<auteur>/<bibliotheque>/mcp.jsonc`), remplacer
   `{env:NOM_DU_MODULE}` par `{env:VOTRE_NOM}` ;
2. écrire `VOTRE_NOM=valeur` dans votre fichier de variables ;
3. aligner `requires.env` du `module.yaml` du module, pour que
   `diagnose` vérifie le bon nom ;
4. régénérer la configuration et redémarrer :
   `./boilersuit module generate <projet>` puis
   `./boilersuit restart <projet>`.

Ces fichiers vivent dans le checkout de l'outil : la modification est
locale, à rejouer si le module est mis à jour. Pour un remappage
durable et automatisé, le point d'accroche est le crochet
`config.d/hooks/post-sync` ([README](../../README.md) § Coutures
d'extension).

## Pour aller plus loin

- Piloter ses instances : [projets.md](projets.md).
- Quand ça ne va pas : [depannage.md](depannage.md).
