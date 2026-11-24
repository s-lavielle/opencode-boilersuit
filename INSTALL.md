# Installation et déploiement

Ce document décrit comment installer la configuration **opencode-boilersuit**
(OpenCode Desktop + Docker) sur une nouvelle machine, pour un nouvel utilisateur. Il liste les prérequis,
les secrets à créer, puis le détail de chaque étape.

Pour le fonctionnement détaillé (architecture, commandes, sécurité), voir le
[README](README.md).

---

# En bref

Prérequis sur l'hôte :

| Composant | Version vérifiée | Obligatoire |
|---|---|---|
| Linux avec serveur graphique X11 (ou XWayland) | Ubuntu 22.04 | oui |
| Docker Engine + plugin Compose v2 | Docker 29.7.2 / Compose 5.5.0 | oui |
| Git, curl, bash, coreutils, iproute2 (`ss`) | — | oui |
| OpenCode Desktop | — | oui (client graphique) |
| Thunderbird + extension « MCP Server » + binaire `thunderbird-mcp` | Thunderbird 140 ESR / MCP 0.1.1 | non — seul module posé sur l'hôte (voir § 2.5 et § 5) |
| Jeton d'accès GitLab (PAT, scope `api`) | — | non (voir § 5) |
| Jeton d'accès GitHub (PAT) | — | non (MCP GitHub, voir § 2.7) |
| Clés API des fournisseurs de modèles (MiMo, OVHcloud) | — | oui (modèles IA) |

> **Modules** — les MCP et binaires (`imap-mini-mcp`, `imap-draft-mcp`,
> `github-mcp-server`, `gortex`…) s'installent **automatiquement dans
> l'image Docker au build**, quand le module est actif : aucune action,
> aucun prérequis sur l'hôte. Seuls les **identifiants** (jetons, clés,
> comptes IMAP) vivent sur l'hôte, dans `~/.config/opencode/` (§ 1.4).

> **Développement de l'outil** (Python, venvs, ancien mode `host`) :
> voir [INSTALL-dev.md](INSTALL-dev.md) — hors parcours d'installation.

Étapes :

```text
1. Cloner le dépôt
2. Passer le checkout en mode nominal (container) : image d'outillage
3. Créer les fichiers de jetons dans ~/.config/opencode/
4. Vérifier la session graphique (X11)
5. Créer les identifiants IMAP du module mail-mini (mailimap)
6. (Optionnel) Installer Thunderbird MCP
7. Démarrer un premier projet : ./boilersuit start <projet>
8. Connecter OpenCode Desktop : ./boilersuit pair <projet>
9. Vérifier : ./boilersuit diagnose <projet>
```

> Mode nominal = **full container** (§ 2.2) : conteneur applicatif +
> conteneur d'outillage, **zéro Python sur l'hôte** — aucun cas
> d'installation ne justifie Python sur l'hôte. L'ancien mode `host`
> (Python sur l'hôte) est historique et à éviter.

---

# En détail

## 1. Prérequis obligatoires

### 1.1 Système et outils

Environnement de référence : **Ubuntu 22.04**. Les autres distributions Linux
avec X11 conviennent, à adapter aux paquets.

| Outil | Rôle | Installation (Ubuntu) | Vérification |
|---|---|---|---|
| Docker Engine + plugin Compose v2 | conteneurs OpenCode | [docs Docker](https://docs.docker.com/engine/install/ubuntu/) | `docker compose version` |
| Git | projets, worktrees | `sudo apt install git` | `git --version` |
| curl | sondage du serveur OpenCode | `sudo apt install curl` | `curl --version` |
| iproute2 (`ss`) | allocation des ports | `sudo apt install iproute2` | `ss -ltn` |
| bash, coreutils, gawk | commande `boilersuit` | installés par défaut | — |

Points à ne pas oublier :

* l'utilisateur doit pouvoir lancer `docker` (groupe `docker` ou équivalent) ;
* Docker doit être démarré ;
* **Aucun Python sur l'hôte** : la CLI `boilersuit` et les runners MCP
  s'exécutent dans l'image d'outillage (§ 2.2) — seul le développement de
  l'outil utilise Python (voir [INSTALL-dev.md](INSTALL-dev.md)).

Node.js n'est **pas** nécessaire sur l'hôte : il est installé dans l'image
Docker.

### 1.2 Session graphique (X11)

Chromium (Playwright) tourne dans le conteneur et affiche ses fenêtres sur le
bureau de l'hôte. Le montage suivant en dépend — il vit dans le fragment
Compose du module `playwright` (`modules/playwright/compose.yaml`, avec les
variables `DISPLAY`/`XAUTHORITY` et le profil seccomp), fusionné à
l'exécution :

```yaml
- ${XAUTHORITY}:/tmp/.Xauthority:ro
- /tmp/.X11-unix:/tmp/.X11-unix:rw
```

Avant le premier démarrage, vérifier :

```bash
echo "$DISPLAY"        # ex. :0 — doit être non vide
echo "$XAUTHORITY"     # chemin d'un fichier .Xauthority existant
ls /tmp/.X11-unix      # socket du serveur X
```

Sous Wayland, XWayland fournit ce socle X11. Si `XAUTHORITY` est vide,
exporter celui de la session, par exemple :

```bash
export XAUTHORITY=/run/user/$(id -u)/gdm/Xauthority
```

⚠️ Sans `DISPLAY` et `XAUTHORITY` définis, le démarrage du conteneur échoue
(spécification de montage invalide dans Compose).

### 1.3 Client : OpenCode Desktop

OpenCode Desktop est l'interface graphique utilisée pour discuter avec les
instances. L'installer sur l'hôte depuis [opencode.ai](https://opencode.ai).

Il ne se connecte pas automatiquement : chaque instance se connecte via un
lien d'appairage généré par `boilersuit pair` (voir § 3.3).

### 1.4 Fichiers de jetons sur l'hôte

Compose injecte ces fichiers dans le conteneur. Les créer dans
`~/.config/opencode/` **avant le premier démarrage** :

| Fichier | Variable | Contenu | Obligatoire |
|---|---|---|---|
| `~/.config/opencode/mimo-token-plan.env` | `MIMO_API_KEY=…` | clé API MiMo (Token Plan Xiaomi) | oui (modèle par défaut) |
| `~/.config/opencode/ovh-ai-endpoints.env` | `OVH_AI_ENDPOINTS_ACCESS_TOKEN=…` | clé API OVHcloud AI Endpoints | oui (exigé par `compose.yaml`) |
| `~/.config/opencode/gitlab-mcp.env` | `MCP_GITLAB_TOKEN=glpat-…` | PAT GitLab, scope `api` | non (MCP GitLab) |
| `~/.config/opencode/github-mcp.env` | `MCP_GITHUB_TOKEN=ghp_…` | PAT GitHub (voir § 2.7) | non (MCP GitHub) |
| `~/.config/opencode/mailmini-mcp.env` | `IMAP_HOST=…`, `IMAP_USER=…`, `IMAP_PASS=…` | identifiants IMAP (mot de passe d'application de préférence) | non (MCP mailmini, voir § 2.3) |
| `~/.config/opencode/imap-mcp.env` | `EMAIL_CREDENTIALS=adresse:mot-de-passe:hôte-imap` | identifiants IMAP (mot de passe d'application de préférence) | non (MCP mail-imap, voir § 2.4) |
| `~/.config/opencode/penpot-mcp.env` | `PENPOT_MCP_KEY=…` | clé MCP personnelle Penpot | non (MCP Penpot, voir § 2.9) |

Création :

```bash
mkdir -p ~/.config/opencode
printf 'MIMO_API_KEY=%s\n' 'votre-cle' > ~/.config/opencode/mimo-token-plan.env
printf 'OVH_AI_ENDPOINTS_ACCESS_TOKEN=%s\n' 'votre-cle' > ~/.config/opencode/ovh-ai-endpoints.env
chmod 600 ~/.config/opencode/*.env
```

⚠️ Les deux premiers fichiers sont déclarés **obligatoires** dans le
`compose.yaml` de base : sans eux, toute commande Compose échoue. Même avec
une seule clé valide, les créer tous les deux (une valeur vide suffit pour
celui non utilisé, ou retirer la ligne correspondante de `compose.yaml` et
le bloc `providers` de `config/opencode.jsonc` — voir § 5).

Les fichiers des modules (`gitlab-mcp.env`, `github-mcp.env`,
`mailmini-mcp.env`, `imap-mcp.env`, `penpot-mcp.env`) sont déclarés dans les
fragments Compose des modules (`modules/<nom>/compose.yaml`, `required:
false`) : ils ne sont injectés que pour les modules actifs.

Ces fichiers ne sont **jamais** versionnés. Ne jamais afficher leur contenu.

## 2. Installation

### 2.1 Récupérer le dépôt

```bash
git clone <url-du-dépôt> ~/opencode-boilersuit
cd ~/opencode-boilersuit
```

Le chemin du dépôt est libre ; le reste du document suppose `~/opencode-boilersuit`.

Le répertoire `skills/` du dépôt est le **catalogue des skills** (versionné,
rien à créer) : les skills actifs de chaque projet y sont copiés dans le
`HOME` de l'instance par `sync` et `asset enable|disable`.

### 2.2 Mode nominal : l'image d'outillage (container)

Le mode **nominal** est le mode **full container** : conteneur
applicatif (OpenCode) **et** conteneur d'outillage — la CLI
`boilersuit` et les runners MCP s'exécutent dans l'image d'outillage
(Python 3.13, `jsonschema`, docker-cli + Compose, git) : **aucun Python,
aucun venv sur l'hôte**. Le code reste monté depuis le checkout, aux
mêmes chemins absolus : les deux modes exécutent strictement le même
code. Détail des montages : README, « Image d'outillage ».

Une fois **par checkout** :

```bash
./boilersuit outillage build
./boilersuit runtime container
```

`runtime container` enregistre le mode pour ce checkout (`runtime` pour
l'état, `runtime host` pour basculer dans l'ancien mode) ; la variable
`OPENCODE_PROJECT_RUNTIME=host|container` reste le forçage par commande
et prime sur l'enregistré. Tant qu'aucune préférence n'est enregistrée,
le lanceur reste sur `host` : ne pas oublier cette étape.

Seule exception : la commande `runtime` s'exécute **toujours sur
l'hôte** avec un `python3` minimal (bibliothèque standard seule) — c'est
elle qui désactive le mode container quand il est cassé (docker absent,
image absente) ; elle ne peut donc pas dépendre de l'image.

#### Ancien mode `host` (historique, à éviter)

L'ancien mode `host` (CLI et runners en Python sur l'hôte) ne concerne
que le **développement de l'outil** : il ne dispense pas de Docker et
aucun cas d'installation nominale ne le justifie. Venvs, `jsonschema` et
environnements sans Docker : [INSTALL-dev.md](INSTALL-dev.md).

### 2.3 MCP mailimap (par défaut)

Le MCP `mailmini` est le projet open source (licence MIT)
[`florianbuetow/imap-mini-mcp`](https://github.com/florianbuetow/imap-mini-mcp) :
un serveur Node qui parle directement au serveur IMAP du fournisseur.
Recherche, lecture (pièces jointes téléchargeables), organisation
(dossiers, labels, étoiles) et brouillons — il ne sait **ni envoyer ni
supprimer** : ces outils n'existent pas, l'envoi reste humain.

```text
OpenCode ──stdio──▶ node /opt/mailmini/dist/index.js ──IMAP :993──▶ serveur IMAP du fournisseur
```

Prérequis :

* une boîte mail IMAP avec mot de passe (ou **mot de passe
  d'application**, de préférence) ;
* Node.js — déjà présent dans l'image.

#### Binaire

Installé **automatiquement** dans l'image au build (script
`modules/mail-mini/image/install.sh`, commit épinglé) — aucune action
requise. Mise à jour de la version épinglée : [INSTALL-dev.md](INSTALL-dev.md).

#### Identifiants IMAP

Créer le fichier de credentials :

```bash
printf 'IMAP_HOST=%s\nIMAP_USER=%s\nIMAP_PASS=%s\n' \
  'mail.exemple.fr' 'adresse@exemple.fr' 'mot-de-passe' \
  > ~/.config/opencode/mailmini-mcp.env
chmod 600 ~/.config/opencode/mailmini-mcp.env
ls -l ~/.config/opencode/mailmini-mcp.env
```

⚠️ `~/.config/opencode/mailmini-mcp.env` est un secret : ne jamais le
versionner ni en afficher le contenu (`cat` interdit).

#### Vérification

```bash
./boilersuit diagnose /chemin/du/projet
```

Le diagnostic vérifie la présence des variables IMAP dans le conteneur et
celle du binaire dans l'image (`modules/mail-mini/check.sh`).

### 2.4 MCP mail-imap (imap-draft-mcp — en retest)

> Module conservé en l'état pour **retest après la montée de version
> d'OpenCode** : les appels d'outils échouent après le premier appel
> (erreurs avalées — bugs amont opencode #60102 et #63555). La voie par
> défaut est le MCP mailimap (§ 2.3).

Le MCP mail-imap est le projet open source (licence MIT)
[`zedong-peng/imap-draft-mcp`](https://github.com/zedong-peng/imap-draft-mcp) :
un binaire statique qui parle directement au serveur IMAP du fournisseur.
Il expose trois outils (`search`, `read`, `draft`) et ne sait **ni envoyer
ni supprimer** : le binaire ne contient aucun code SMTP, l'envoi reste
humain. Les brouillons préparés par les agents sont relus et envoyés
depuis le client mail de l'utilisateur.

```text
OpenCode ──stdio──▶ imap-draft-mcp ──IMAP :993──▶ serveur IMAP du fournisseur
```

Prérequis :

* une boîte mail IMAP avec mot de passe (ou **mot de passe
  d'application**, de préférence).

#### Binaire

Installé **automatiquement** dans l'image au build (script
`modules/mail-imap/image/install.sh`, release + SHA256 épinglés) —
aucune action requise. Mise à jour de la version épinglée :
[INSTALL-dev.md](INSTALL-dev.md).

#### Identifiants IMAP

Créer le fichier de credentials :

```bash
printf 'EMAIL_CREDENTIALS=%s\n' 'adresse@exemple.fr:mot-de-passe:imap.fournisseur.fr' \
  > ~/.config/opencode/imap-mcp.env
chmod 600 ~/.config/opencode/imap-mcp.env
ls -l ~/.config/opencode/imap-mcp.env
```

Format : `adresse:mot-de-passe[:hôte-imap[:port]]` — sans hôte, il est
deviné depuis le domaine ; port 993 avec TLS par défaut.

⚠️ `~/.config/opencode/imap-mcp.env` est un secret : ne jamais le
versionner ni en afficher le contenu (`cat` interdit).

#### Vérification

```bash
./boilersuit diagnose /chemin/du/projet
```

Le diagnostic vérifie la présence de `EMAIL_CREDENTIALS` dans le conteneur
et celle du binaire dans l'image (`modules/mail-imap/check.sh`).

### 2.5 Thunderbird MCP (optionnel)

Module optionnel : voir § 5 pour un déploiement sans Thunderbird. Les
emails sont par défaut accessibles sans Thunderbird via les MCP mail
(§ 2.3) ; ce module couvre en plus les contacts et calendriers *via*
Thunderbird.

Le Thunderbird MCP est le projet open source (licence MIT)
[`mareurs/thunderbird-mcp`](https://github.com/mareurs/thunderbird-mcp) :
une extension Thunderbird (serveur HTTP local) et un binaire Rust qui la
relaie en stdio aux clients MCP.

```text
OpenCode ──stdio──▶ thunderbird-mcp-linux-x86_64 ──HTTP :45678──▶ extension ──▶ Thunderbird
```

Prérequis côté Thunderbird :

* Thunderbird 115 ou ultérieur (vérifié avec 140 ESR) ;
* l'extension **« MCP Server »** (v0.1.1), qui écoute sur `127.0.0.1:45678` ;
* le binaire `thunderbird-mcp-linux-x86_64` (v0.1.1) dans `~/thunderbird-mcp/`.

#### Extension

Deux options :

* depuis la galerie officielle : Thunderbird → **Add-ons and Themes** →
  rechercher « MCP Server » → Installer
  ([addons.thunderbird.net](https://addons.thunderbird.net/en-US/thunderbird/addon/mcp-server/)) ;
* ou depuis le fichier `mcp-server.xpi` de la release (Add-ons and Themes →
  roue crantée → Install Add-on From File), puis redémarrer Thunderbird.

Au premier démarrage, l'extension crée **elle-même** le fichier
`~/.thunderbird-mcp-auth` (secret partagé avec le binaire). Pas de
configuration manuelle de ce fichier.

#### Binaire

Télécharger l'asset `thunderbird-mcp-linux-x86_64` de la
[release v0.1.1](https://github.com/mareurs/thunderbird-mcp/releases/tag/v0.1.1) :

```bash
mkdir -p ~/thunderbird-mcp
curl -fsSL -o ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64 \
  https://github.com/mareurs/thunderbird-mcp/releases/download/v0.1.1/thunderbird-mcp-linux-x86_64
chmod +x ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64
ls -l ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64
```

Vérification d'intégrité (asset v0.1.1) :

```bash
sha256sum ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64
# attendu : d86e8275937583de6adfc457c92431c953712863f11eeffc94f1db44aa795d3c
```

Alternative : compiler depuis les sources (Rust stable) —
`git clone https://github.com/mareurs/thunderbird-mcp && cargo build --release`,
le binaire est alors `target/release/thunderbird-mcp` (le renommer ou adapter
le chemin dans `config/opencode.jsonc`).

⚠️ `~/.thunderbird-mcp-auth` est un secret : ne jamais le versionner ni
l'afficher (`cat` interdit).

#### Vérification

```bash
ls -l ~/.thunderbird-mcp-auth
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:45678/
```

Un code quelconque (y compris `4xx`) prouve que le serveur de l'extension
répond ; `000` ou timeout = extension inactive ou non installée.

Limites connues du MCP (staléité IMAP, dossier spam, `create_event`
dialogué…) : voir le README du projet amont.

### 2.6 Adapter la configuration à son GitLab (si MCP GitLab)

L'URL de l'API GitLab est écrite dans `modules/gitlab/mcp.jsonc`
(`GITLAB_API_URL`, instance `gitlab.makina-corpus.net`), recopiée dans la
région générée `// BEGIN modules` de `config/opencode.jsonc`. Pour une autre
instance, l'adapter dans le module puis régénérer la configuration de
l'instance (`./boilersuit asset generate <projet>` ou `sync`) et `restart`.

Créer son jeton sur GitLab : avatar → Edit profile → Access tokens → Add new
token, scope `api`, puis le stocker dans
`~/.config/opencode/gitlab-mcp.env` (voir § 1.4). Vérifier le jeton :

```bash
source ~/.config/opencode/gitlab-mcp.env
curl -s -o /dev/null -w '%{http_code}\n' \
  https://gitlab.makina-corpus.net/api/v4/user \
  -H "Authorization: Bearer $MCP_GITLAB_TOKEN"
```

`200` : jeton accepté. `401` : jeton invalide ou expiré.

### 2.7 MCP GitHub (module `github`, optionnel)

Le MCP GitHub est le [GitHub MCP Server
officiel](https://github.com/github/github-mcp-server) : un binaire
statique Go qui parle directement aux API REST et GraphQL. Le périmètre
du module est complet (`--toolsets all`) : issues, pull requests, dépôts,
actions, code scanning, notifications, projects, gists, discussions…

#### Activation sur un projet

```bash
./boilersuit asset enable <projet> github --type module --cascade
```

`--cascade` active aussi les fragments de contexte `github-base`
(`repository.github`) et `git-tags` (`tickets.labels`). Déclarer ensuite
le dépôt dans le contexte projet — **la source de vérité** est
`opencode-home/<instance>/.config/opencode/project-context.yaml` (voir
§ 3.2) ; sa copie `agent/context/project-context.yaml` est régénérée à
chaque synchro et ne doit jamais être éditée :

```yaml
repository:
  github:
    url: "https://github.com/compte/projet"   # obligatoire
    repo: "compte/projet"                     # recommandé (owner/repo)
```

Puis construire et redémarrer l'instance (voir « Binaire » ci-dessous) :

```bash
./boilersuit build <projet> && ./boilersuit restart <projet>
```

#### Binaire

Installé **automatiquement** dans l'image au build (script
`modules/github/image/install.sh`, release + SHA256 épinglés) — aucune
action requise. Mise à jour de la version épinglée : [INSTALL-dev.md](INSTALL-dev.md).

#### Jeton GitHub

Créer un PAT GitHub (avatar → Settings → Developer settings → Personal
access tokens), avec les scopes selon les outils voulus — pour le
périmètre complet : `repo`, `workflow`, `read:org`, `project`, `gist`,
`notifications`, `read:user` — puis le stocker dans
`~/.config/opencode/github-mcp.env` (voir § 1.4) :

```bash
printf 'MCP_GITHUB_TOKEN=%s\n' 'votre-pat' > ~/.config/opencode/github-mcp.env
chmod 600 ~/.config/opencode/github-mcp.env
```

⚠️ `~/.config/opencode/github-mcp.env` est un secret : ne jamais le
versionner ni en afficher le contenu (`cat` interdit).

#### Vérification

```bash
./boilersuit diagnose /chemin/du/projet
```

Le diagnostic vérifie la présence de `MCP_GITHUB_TOKEN` dans le
conteneur et teste le jeton contre l'API REST GitHub
(`modules/github/check.sh`).

#### GitHub Enterprise Server / ghe.com

Ajouter `--gh-host <url>` (ou la variable `GITHUB_HOST`) à la commande
du serveur dans `modules/github/mcp.jsonc`, puis `restart` l'instance.

### 2.8 MCP Gortex (module `gortex`, optionnel)

Le MCP `gortex` est le graphe de connaissance du code du dépôt
([zzet/gortex](https://github.com/zzet/gortex)) : il indexe le dépôt en
graphe — exploration, relations entre symboles, blast radius (« si je
change ça, qu'est-ce qui casse ? ») — et remplace plusieurs lectures de
fichiers. Méthode d'usage : `modules/gortex/rules/usage.md`.

```text
OpenCode ──stdio──▶ gortex (MCP) ──▶ graphe indexé du dépôt
```

#### Binaire

Installé **automatiquement** dans l'image au build (script
`modules/gortex/image/install.sh`, `GORTEX_VERSION` épinglée + SHA256
vérifiée) — aucune action requise. Mise à jour de la version épinglée :
[INSTALL-dev.md](INSTALL-dev.md).

#### Activation et vérification

```bash
./boilersuit asset enable <projet> gortex --type module
./boilersuit build <projet> && ./boilersuit restart <projet>
```

Aucun secret, aucun montage Compose. Pas de `check.sh` dédié : vérifier
la connexion du serveur avec `./boilersuit status <projet>`.

### 2.9 MCP Penpot (module `penpot`, optionnel)

Le MCP `penpot` accède aux **maquettes Penpot** en lecture et en écriture,
via le MCP distant officiel de l'instance Penpot (`design.penpot.app`).
Usage : `modules/penpot/rules/usage.md` et `session-penpot.md`.

#### Clé MCP personnelle

Activer le MCP dans Penpot (votre compte → Intégrations → MCP Server),
puis copier la clé dans le fichier de credentials :

```bash
printf 'PENPOT_MCP_KEY=%s\n' 'votre-cle' \
  > ~/.config/opencode/penpot-mcp.env
chmod 600 ~/.config/opencode/penpot-mcp.env
```

⚠️ `~/.config/opencode/penpot-mcp.env` est un secret : ne jamais le
versionner ni en afficher le contenu (`cat` interdit).

#### Activation et vérification

```bash
./boilersuit asset enable <projet> penpot --type module
./boilersuit restart <projet>
./boilersuit diagnose <projet>
```

Le diagnostic vérifie la présence de `PENPOT_MCP_KEY` dans le conteneur
et teste la clé contre le serveur MCP Penpot (`modules/penpot/check.sh`).

## 3. Premier démarrage

### 3.1 Démarrer une instance

```bash
./boilersuit start /chemin/absolu/du/projet
```

Le script crée l'instance (port, `HOME` isolé, `.env.d/<instance>.env`,
configuration OpenCode), démarre le runner MCP, construit l'image Docker au
besoin (premier démarrage : plusieurs minutes, téléchargements Node.js,
OpenCode, Playwright), puis attend que le serveur soit joignable.

À la fin :

```text
[OK] OpenCode est prêt.

  Projet  : /chemin/absolu/du/projet
  Serveur : http://127.0.0.1:4101
```

Le port varie selon les instances déjà présentes (base `4096`) : ne pas le
figer en dur.

Le serveur est accessible localement. Les routes `/api/*` exigent le Basic
auth `opencode:<mot-de-passe>` ; le mot de passe est celui de
`.env.d/<instance>.env` (`OPENCODE_PASSWORD`), généré automatiquement.

### 3.2 État du contexte projet

Au démarrage, l'état de `project-context.yaml` est affiché (valide / incomplet
/ absent / invalide). Un contexte incomplet n'interrompt jamais le démarrage.
Le remplir progressivement dans
`opencode-home/<instance>/.config/opencode/project-context.yaml` (le schéma
JSON voisin, **généré** depuis le catalogue de fragments `contexts/` selon
l'état de l'instance, guide la saisie dans les IDE), puis :

```bash
./boilersuit validate-context /chemin/absolu/du/projet
```

### 3.3 Connecter OpenCode Desktop

Avec le conteneur démarré :

```bash
./boilersuit pair /chemin/absolu/du/projet
```

Un lien d'appairage à usage unique est affiché : `boilersuit` propose de
l'ouvrir directement dans le navigateur par défaut (`y` pour accepter).
L'ouverture passe par `xdg-open` dans l'environnement de la commande
(mode host), puis en repli par le **démon d'ouverture** côté hôte
(`tools/urlrelayd.sh`, démarré avec la stack par `boilersuit start`) —
seul l'hôte peut lancer un navigateur, la commande tournant parfois dans
un conteneur (mode container).

Les sessions disposent de la même voie pour ouvrir une page au besoin :
builtin `boilersuit.web.open` (outil MCP `host_run`), qui exécute
`boilersuit open-url <url>`.

Si l'ouverture échoue (session SSH, pas de navigateur, démon inactif),
les causes sont affichées et le lien reste disponible : le copier dans
OpenCode Desktop (ou un autre client OpenCode v2) pour connecter le client
à l'instance. Répéter l'opération pour chaque projet.

## 4. Vérifications

```bash
./boilersuit diagnose /chemin/absolu/du/projet
```

`diagnose` contrôle Docker, le conteneur, le serveur, le `HOME` de l'instance,
le jeton GitLab (présence et test contre l'API) et les MCP. C'est la première
commande à lancer en cas de problème.

Contrôles complémentaires :

```bash
# État de synthèse
./boilersuit status /chemin/absolu/du/projet

# Santé du serveur (adapter le port)
source .env.d/<instance>.env
curl -s -u "opencode:$OPENCODE_PASSWORD" http://127.0.0.1:$OPENCODE_PORT/api/info

# Toutes les instances gérées (port, conteneur, runner, serveur)
./boilersuit list
```

Résultat attendu pour `status` :

```text
[OK] Conteneur : EN MARCHE
[OK] Serveur : ACTIF

✓ gitlab          connected
✓ mailmini        connected
```

## 5. Déploiement allégé (sans MCP mail, sans Thunderbird et/ou sans GitLab)

La configuration par défaut suppose le MCP mailimap et un jeton GitLab.
Pour s'en passer, adapter les fichiers de configuration **avant** le
premier démarrage.

Sans MCP mailimap (ni MCP mail-imap) :

* ne pas créer `~/.config/opencode/mailmini-mcp.env` ni
  `~/.config/opencode/imap-mcp.env` (prérequis non bloquants —
  `required: false` côté Compose) ;
* ne pas activer les modules `mail-mini` et `mail-imap` : leurs
  `image/install.sh` ne s'exécutent alors pas au build de l'image, et
  leurs serveurs MCP (blocs `mailmini` et `mail-imap`) restent absents de
  la région générée `// BEGIN modules` de `config/opencode.jsonc`.

Sans Thunderbird MCP :

* ne pas activer le module `thunderbird` : ses deux montages
  (`${HOME}/thunderbird-mcp:/opt/thunderbird-mcp:ro` et
  `${HOME}/.thunderbird-mcp-auth:/tmp/opencode-home/.thunderbird-mcp-auth:ro`)
  vivent dans son fragment Compose `modules/thunderbird/compose.yaml`, qui
  n'est pas fusionné tant que le module est inactif (sinon Docker crée des
  répertoires vides à la place des fichiers, et le MCP Thunderbird ne peut
  pas démarrer) — son bloc `thunderbird` MCP reste absent de la région
  générée.

Sans MCP GitLab :

* ne pas activer le module `gitlab` : bloc `gitlab` MCP et injection de
  `gitlab-mcp.env` suivent l'activation du module ;
* ne pas créer `~/.config/opencode/gitlab-mcp.env`.

Sans fournisseur OVHcloud (ou MiMo) :

* retirer le fichier correspondant des `env_file` du `compose.yaml` de
  base ;
* retirer le bloc `providers` correspondant de `config/opencode.jsonc` ;
  le modèle par défaut (`model`) doit rester défini sur un fournisseur
  configuré.

Pour les instances déjà créées, désactiver les modules concernés puis
redémarrer — les blocs MCP et les montages Compose sont régénérés à partir
des modules actifs, jamais édités à la main :

```bash
./boilersuit asset disable <projet> mail-mini mail-imap thunderbird gitlab --type module
./boilersuit restart <projet>
```

(Seuls les modules réellement activés sont à lister ; `./boilersuit asset
list <projet> --type module` donne l'état.) Les ajustements de fournisseurs
(`providers`), eux, se font dans la copie locale
`opencode-home/<instance>/.config/opencode/opencode.jsonc`, puis
`./boilersuit restart <projet>`.

## 6. Mises à jour

```bash
cd ~/opencode-boilersuit
git pull

# Reconfigurer une instance existante (AGENTS.md, rules/, skills actifs,
# schéma de contexte assemblé — jamais opencode.jsonc, project-context.yaml
# ni contexts.yaml)
./boilersuit sync /chemin/absolu/du/projet

# Après modification du Dockerfile ou mise à jour d'OpenCode
./boilersuit build /chemin/absolu/du/projet
./boilersuit restart /chemin/absolu/du/projet
```

La version d'OpenCode Server et les mises à jour des dépendances
épinglées des modules relèvent du développement de l'outil :
[INSTALL-dev.md](INSTALL-dev.md).

## 7. Désinstallation

```bash
# Supprimer une instance (jamais le projet source)
./boilersuit forget /chemin/absolu/du/projet

# Arrêter les autres instances
./boilersuit list
./boilersuit stop /chemin/absolu/du/projet

# Supprimer le dépôt et l'image
rm -rf ~/opencode-boilersuit
docker image ls | grep -i opencode
docker image rm <image>

# Facultatif : secrets et Thunderbird MCP
rm -rf ~/thunderbird-mcp ~/.thunderbird-mcp-auth ~/.config/opencode/*.env
```

`forget` demande une confirmation et supprime conteneur, projet Compose,
`HOME` de l'instance et réservation de port. Les sessions OpenCode de
l'instance sont perdues.

## 8. Dépannages

| Symptôme | Cause probable | Remède |
|---|---|---|
| `open .env.d/….env: no such file` ou « empty section between colons » | commande `docker compose` tapée à la main sans environnement | utiliser `./boilersuit` (ou `--env-file .env.d/<instance>.env -p <projet>`) |
| `env file … mimo-token-plan.env not found` | fichier de jeton absent | § 1.4 |
| erreur de montage `:/tmp/.Xauthority` | `XAUTHORITY` non défini | § 1.2 |
| `permission denied` sur le socket Docker | utilisateur hors du groupe `docker` | ajouter au groupe, re-login |
| `Démarrage du runner MCP…` (ou `du runner hôtes (host-runner)…`) puis échec | ancien mode `host` : venv absent ou Python < 3.13 (venvs : [INSTALL-dev.md](INSTALL-dev.md)) ; mode container : image d'outillage absente | § 2.2 |
| `MCP GitLab n'est pas connecté` | jeton absent/expiré ou image non reconstruite | `./boilersuit diagnose <projet>` ; puis `build` + `restart` |
| Thunderbird MCP `disconnected` | extension inactive ou binaire/fichier d'authentification absents | § 2.5, puis `restart` |
| mailmini `disconnected` | `IMAP_HOST`/`IMAP_USER`/`IMAP_PASS` absents ou binaire absent de l'image | § 2.3 ; `build` puis `restart` |
| mail-imap `disconnected` | `EMAIL_CREDENTIALS` absent ou binaire absent de l'image (module non actif au build) | § 2.4 ; `build` puis `restart` |
| port déjà attribué inattendu | réservation conservée dans `opencode-home/.ports` | normal : `forget` libère le port |
| Chromium ne s'affiche pas | pas de session X11 / droits X | § 1.2 ; vérifier `xhost` et `/tmp/.X11-unix` |

Commandes Docker de diagnostic manuel (avec le bon environnement) :

```bash
docker compose --env-file .env.d/<instance>.env -p <projet Compose> ps
docker compose --env-file .env.d/<instance>.env -p <projet Compose> logs -f opencode
```

Le nom du projet Compose est `opencode-<nom>-<hash>` (affiché par
`boilersuit status`).

## 9. Rappels de sécurité

* `~/.config/opencode/*.env`, `~/.thunderbird-mcp-auth`, `.env.d/*.env` et
  `opencode-home/*` contiennent des secrets ou des données sensibles : ne
  jamais les versionner, ni les afficher.
* Le serveur OpenCode n'est destiné qu'à un usage **local** : ne pas exposer
  les ports hors de la machine.
* L'isolation par conteneur est une isolation pratique, pas une sandbox de
  sécurité absolue (voir « Sécurité » dans le [README](README.md)).
