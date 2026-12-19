# Installation et déploiement

Ce document décrit comment installer le **socle** d'opencode-boilersuit
(OpenCode Desktop + Docker) sur une nouvelle machine : le minimum pour
que l'outil fonctionne — prérequis, secrets, puis le détail de chaque
étape.

Les **éléments optionnels** (modules mail, forge, Thunderbird, gortex,
penpot, playwright…) s'activent et se désactivent à la demande après
l'installation : chacun est documenté dans son dépôt
(`modules/<auteur>/<bibliotheque>/README.md`). Le fonctionnement détaillé (architecture,
commandes, sécurité) : [README](README.md).

Prérequis sur l'hôte :

| Composant | Version vérifiée | Obligatoire |
|---|---|---|
| Linux (avec bureau graphique si module `microsoft/playwright-mcp`) | Ubuntu 22.04 | oui |
| Docker Engine + plugin Compose v2 | Docker 29.7.2 / Compose 5.5.0 | oui |
| Git, curl, bash, coreutils, iproute2 (`ss`) | — | oui |
| OpenCode Desktop | — | oui (client graphique) |
| Clés API des fournisseurs de modèles (MiMo, OVHcloud) | — | oui (modèles IA) |

> **Éléments optionnels** — leurs MCP et binaires s'installent
> **automatiquement dans l'image Docker au build**, quand le module est
> actif : aucune action, aucun prérequis sur l'hôte (sauf Thunderbird,
> posé sur l'hôte, et X11 pour `playwright`). Identifiants, activation
> et vérification : `modules/<auteur>/<bibliotheque>/README.md`.

> **Développement de l'outil** (Python, venvs, ancien mode `host`) :
> voir [INSTALL-dev.md](INSTALL-dev.md) — hors parcours d'installation.

Étapes :

```text
1. Cloner le dépôt
2. Construire l'image d'outillage et activer le mode container
   (./boilersuit outillage build puis ./boilersuit runtime container)
3. Créer les fichiers de jetons des fournisseurs dans ~/.config/opencode/
4. Démarrer un premier projet : ./boilersuit start <projet>
5. Connecter OpenCode Desktop : ./boilersuit pair <projet>
6. Vérifier : ./boilersuit diagnose <projet>
7. (Au besoin) Activer les éléments optionnels : modules/<auteur>/<bibliotheque>/README.md
```

> L'**image d'outillage** est un conteneur qui exécute les scripts de
> l'outil (la commande `boilersuit` et les runners) à la place de
> l'hôte : c'est le mode d'exécution **nominal**, et il ne demande
> **rien à installer sur l'hôte** (ni Python, ni venv). Détail : § 2.2.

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

### 1.2 Client : OpenCode Desktop

OpenCode Desktop est l'interface graphique utilisée pour discuter avec les
instances. L'installer sur l'hôte depuis [opencode.ai](https://opencode.ai).

Il ne se connecte pas automatiquement : chaque instance se connecte via un
lien d'appairage généré par `boilersuit pair` (voir § 3.3).

### 1.3 Fichiers de jetons sur l'hôte

Compose injecte ces fichiers dans le conteneur. Les créer dans
`~/.config/opencode/` **avant le premier démarrage** :

| Fichier | Variable | Contenu | Obligatoire |
|---|---|---|---|
| `~/.config/opencode/mimo-token-plan.env` | `MIMO_API_KEY=…` | clé API MiMo (Token Plan Xiaomi) | oui (modèle par défaut) |
| `~/.config/opencode/ovh-ai-endpoints.env` | `OVH_AI_ENDPOINTS_ACCESS_TOKEN=…` | clé API OVHcloud AI Endpoints | oui (exigé par `compose.yaml`) |

Création :

```bash
mkdir -p ~/.config/opencode
printf 'MIMO_API_KEY=%s\n' 'votre-cle' > ~/.config/opencode/mimo-token-plan.env
printf 'OVH_AI_ENDPOINTS_ACCESS_TOKEN=%s\n' 'votre-cle' > ~/.config/opencode/ovh-ai-endpoints.env
chmod 600 ~/.config/opencode/*.env
```

⚠️ Ces deux fichiers sont déclarés **obligatoires** dans le
`compose.yaml` de base : sans eux, toute commande Compose échoue. Même
avec une seule clé valide, les créer tous les deux (une valeur vide
suffit pour celui non utilisé, ou retirer la ligne correspondante de
`compose.yaml` et le bloc `providers` de `config/opencode.jsonc`).

Pour renoncer à un fournisseur : retirer son fichier des `env_file` de
`compose.yaml` et son bloc `providers` de `config/opencode.jsonc` ; le
modèle par défaut (`model`) doit rester défini sur un fournisseur
configuré.

Les jetons des **éléments optionnels** (GitLab, GitHub, IMAP, Penpot…)
se créent lors de l'activation de chaque module — `modules/<auteur>/<bibliotheque>/README.md`.
Ils sont déclarés dans les fragments Compose des modules
(`required: false`) et n'injectés que pour les modules actifs.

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

### 2.2 Mode nominal : les scripts tournent dans un conteneur

L'outil s'exécute via deux conteneurs : le **conteneur applicatif**
(OpenCode, créé par `boilersuit start`) et le **conteneur d'outillage**,
qui exécute les scripts de gestion — la commande `boilersuit` et les
runners MCP. C'est le mode d'exécution **nominal** : ces scripts
tournent dans l'image d'outillage (qui contient déjà Python 3.13,
`jsonschema`, docker-cli + Compose, git) — **rien à installer sur
l'hôte**. Le code reste monté depuis le checkout, aux mêmes chemins
absolus : les deux modes d'exécution exécutent strictement le même code.
Détail des montages : README, « Image d'outillage ».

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

### 2.3 Éléments optionnels (modules)

Le socle ci-dessus suffit à faire tourner l'outil. Les **éléments
optionnels** (mail, GitLab, GitHub, Thunderbird, gortex, penpot,
playwright…) s'activent et se désactivent ensuite à la demande, par
projet :

```bash
./boilersuit asset enable <projet> <module> --type module     # --cascade : + dépendances
./boilersuit build <projet> && ./boilersuit restart <projet>  # si le module installe dans l'image
./boilersuit asset list <projet> --type module                # état des modules
./boilersuit asset disable <projet> <module> --type module    # désactivation
```

Chaque module porte **sa propre documentation** :
`modules/<auteur>/<bibliotheque>/README.md` — ce qu'il fait, ses prérequis (X11 pour
`playwright`, Thunderbird côté hôte…), ses identifiants
(`~/.config/opencode/*.env`), sa vérification (`diagnose`, `check.sh`),
sa désactivation. Les MCP et binaires des modules s'installent
automatiquement dans l'image au build quand ils sont actifs.

Les règles, skills et fragments de settings suivent le même principe
(`boilersuit asset enable|disable`, familles `rule`, `skill`,
`context`) : voir le README, section « Assets ».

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

### 3.2 État des settings du projet

Au démarrage, l'état de `project-settings.yaml` est affiché (valide / incomplet
/ absent / invalide). Un contexte incomplet n'interrompt jamais le démarrage.
Le remplir progressivement dans
`opencode-home/<instance>/.config/opencode/project-settings.yaml` (le schéma
JSON voisin, **généré** depuis le catalogue de fragments `settings/` selon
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
la commande relais `boilersuit.web.open` (outil MCP `host_run`, déclarée
dans `host-runner/commands/open-url.yaml`, canal `url`).

Si l'ouverture échoue (session SSH, pas de navigateur, démon inactif),
les causes sont affichées et le lien reste disponible : le copier dans
OpenCode Desktop (ou un autre client OpenCode v2) pour connecter le client
à l'instance. Répéter l'opération pour chaque projet.

## 4. Vérifications

```bash
./boilersuit diagnose /chemin/absolu/du/projet
```

`diagnose` contrôle Docker, le conteneur, le serveur, le `HOME` de
l'instance, ainsi que les jetons et MCP des **modules actifs**. C'est la
première commande à lancer en cas de problème.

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

Résultat attendu pour `status` (les modules actifs apparaissent
connectés) :

```text
[OK] Conteneur : EN MARCHE
[OK] Serveur : ACTIF

✓ <module>        connected
```

## 5. Mises à jour

```bash
cd ~/opencode-boilersuit
git pull

# Reconfigurer une instance existante (AGENTS.md, rules/, skills actifs,
# schéma de contexte assemblé — jamais opencode.jsonc, project-settings.yaml
# ni settings.yaml)
./boilersuit sync /chemin/absolu/du/projet

# Après modification du Dockerfile ou mise à jour d'OpenCode
./boilersuit build /chemin/absolu/du/projet
./boilersuit restart /chemin/absolu/du/projet
```

La version d'OpenCode Server et les mises à jour des dépendances
épinglées des modules relèvent du développement de l'outil :
[INSTALL-dev.md](INSTALL-dev.md).

## 6. Désinstallation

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

# Facultatif : secrets
rm -rf ~/.config/opencode/*.env
```

`forget` demande une confirmation et supprime conteneur, projet Compose,
`HOME` de l'instance et réservation de port. Les sessions OpenCode de
l'instance sont perdues.

## 7. Dépannages

| Symptôme | Cause probable | Remède |
|---|---|---|
| `open .env.d/….env: no such file` ou « empty section between colons » | commande `docker compose` tapée à la main sans environnement | utiliser `./boilersuit` (ou `--env-file .env.d/<instance>.env -p <projet>`) |
| `env file … mimo-token-plan.env not found` | fichier de jeton absent | § 1.3 |
| `permission denied` sur le socket Docker | utilisateur hors du groupe `docker` | ajouter au groupe, re-login |
| `Démarrage du runner MCP…` (ou `du runner hôtes (host-runner)…`) puis échec | ancien mode `host` : venv absent ou Python < 3.13 (venvs : [INSTALL-dev.md](INSTALL-dev.md)) ; mode container : image d'outillage absente | § 2.2 |
| port déjà attribué inattendu | réservation conservée dans `opencode-home/.ports` | normal : `forget` libère le port |

Les dépannages des **éléments optionnels** (MCP `disconnected`,
identifiants absents, X11…) : `modules/<auteur>/<bibliotheque>/README.md`.

Commandes Docker de diagnostic manuel (avec le bon environnement) :

```bash
docker compose --env-file .env.d/<instance>.env -p <projet Compose> ps
docker compose --env-file .env.d/<instance>.env -p <projet Compose> logs -f opencode
```

Le nom du projet Compose est `opencode-<nom>-<hash>` (affiché par
`boilersuit status`).

## 8. Rappels de sécurité

* `~/.config/opencode/*.env`, `.env.d/*.env`, `opencode-home/*` et les
  secrets des modules (ex. `~/.thunderbird-mcp-auth`) contiennent des
  secrets ou des données sensibles : ne jamais les versionner, ni les
  afficher.
* Le serveur OpenCode n'est destiné qu'à un usage **local** : ne pas exposer
  les ports hors de la machine.
* L'isolation par conteneur est une isolation pratique, pas une sandbox de
  sécurité absolue (voir « Sécurité » dans le [README](README.md)).
