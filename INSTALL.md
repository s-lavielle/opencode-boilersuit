# Installation et déploiement

Déploiement du **socle** opencode-boilersuit sur un poste Linux : un
conteneur OpenCode par projet, les deux runners MCP et la commande
`boilersuit` pour piloter le tout. L'installation est automatisée par
[`install.sh`](install.sh) ; ce document détaille chaque étape et le mode
manuel.

> **Résumé** : `git clone` puis `./install.sh` — puis § 3 pour le premier
> démarrage d'un projet.

---

## 1. Prérequis obligatoires

### 1.1 Système et outils

Environnement de référence : **Ubuntu 22.04**. Les autres distributions
Linux conviennent, à adapter aux paquets.

| Outil | Rôle | Installation (Ubuntu) | Vérification |
|---|---|---|---|
| Docker Engine + plugin Compose v2 | conteneurs OpenCode | [docs Docker](https://docs.docker.com/engine/install/ubuntu/) | `docker compose version` |
| Git | projets | `sudo apt install git` | `git --version` |
| curl | sondage du serveur OpenCode | `sudo apt install curl` | `curl --version` |
| iproute2 (`ss`) | allocation des ports | `sudo apt install iproute2` | `ss -ltn` |
| Python 3 (stdlib) | commande `runtime` (toujours sur l'hôte) | `sudo apt install python3` | `python3 --version` |
| bash, coreutils | commande `boilersuit` | installés par défaut | — |

Points à ne pas oublier :

* l'utilisateur doit pouvoir lancer `docker` (groupe `docker` ou
  équivalent) ;
* Docker doit être démarré ;
* **Aucune dépendance Python sur l'hôte** : la CLI `boilersuit` et les
  runners MCP s'exécutent dans l'image d'outillage (§ 2.2) — seul le
  développement de l'outil utilise Python (voir
  [INSTALL-dev.md](INSTALL-dev.md)).

Node.js n'est **pas** nécessaire sur l'hôte : il est installé dans
l'image Docker (proxy MCP des runners).

### 1.2 Client : OpenCode Desktop

OpenCode Desktop est l'interface graphique utilisée pour discuter avec
les instances. L'installer sur l'hôte depuis
[opencode.ai](https://opencode.ai).

Il ne se connecte pas automatiquement : chaque instance se connecte via
un lien d'appairage généré par `boilersuit pair` (voir § 3.2).

### 1.3 Variables sur l'hôte (jetons des fournisseurs)

**Aucune clé n'est nécessaire par défaut** : le gabarit n'embarque
aucune API d'inférence — l'installation reste vanilla, chacun connecte
ses comptes avec `/connect` ou `opencode auth login`, comme dans OpenCode
nu. Les clés ne sont exigées que par les fournisseurs ajoutés au gabarit
avec `boilersuit provider add` (qui écrit la région `providers` de
`config/opencode.jsonc` — les instances créées ensuite en héritent) :

```bash
./boilersuit provider add mimo --preset mimo        # MiMo Token Plan
./boilersuit provider add ovhcloud --preset ovhcloud
./boilersuit provider list                          # ce qui est déclaré
```

Chaque provider déclare sa clé par une variable d'environnement (celle du
preset, ou `--api-key-env <VAR>`). Ces variables vivent dans un seul
fichier, `~/.config/opencode/boilersuit.env`, injecté par Compose dans le
conteneur :

| Variable | Contenu |
|---|---|
| `MIMO_API_KEY=…` | clé API MiMo (Token Plan Xiaomi) — preset `mimo` |
| `OVH_AI_ENDPOINTS_ACCESS_TOKEN=…` | clé API OVHcloud AI Endpoints — preset `ovhcloud` |
| `<VOTRE_VAR>=…` | toute variable déclarée par `--api-key-env` |

```bash
mkdir -p ~/.config/opencode
printf 'MIMO_API_KEY=%s\n' 'votre-cle' > ~/.config/opencode/boilersuit.env
chmod 600 ~/.config/opencode/boilersuit.env
```

Pour renoncer à un fournisseur : `boilersuit provider remove <id>` retire
son bloc et les défauts qui le référencent ; retirer ensuite sa variable
du fichier de variables.

Les anciens fichiers par famille (`mimo-token-plan.env`,
`ovh-ai-endpoints.env`) restent lus : une installation existante continue
de marcher sans rien changer. Les variables manquantes se voient au
`./boilersuit diagnose <projet>` (section « Variables ») ; le démarrage
les signale aussi, sans bloquer.

Ces fichiers ne sont **jamais** versionnés. Ne jamais afficher leur
contenu.

Les jetons des **modules** actifs (GitLab, GitHub, Penpot, mail,
skill-distiller) vont dans le même fichier : la liste des variables est
dans
[docs/utilisateur/variables-environnement.md](docs/utilisateur/variables-environnement.md).

## 2. Installation

### 2.1 Récupérer le dépôt et lancer l'installation

```bash
git clone <url-du-dépôt> ~/opencode-boilersuit
cd ~/opencode-boilersuit
./install.sh
```

Le chemin du dépôt est libre ; le reste du document suppose
`~/opencode-boilersuit`. Le script vérifie les prérequis, prépare les
jetons (§ 1.3), construit les images (§ 2.2) et enregistre le mode
d'exécution nominal. Étapes manuelles ci-dessous si vous préférez les
contrôler une par une.

### 2.2 Mode nominal : les scripts tournent dans un conteneur

L'outil s'exécute via deux conteneurs : le **conteneur applicatif**
(OpenCode, créé par `boilersuit start`) et le **conteneur d'outillage**,
qui exécute les scripts de gestion — la commande `boilersuit` et les
runners MCP. C'est le mode d'exécution **nominal** : ces scripts tournent
dans l'image d'outillage (Python 3.13, docker-cli + Compose, git) —
**rien à installer sur l'hôte**. Le code reste monté depuis le checkout,
aux mêmes chemins absolus : les deux modes d'exécution exécutent
strictement le même code.

Une image se construit ; le conteneur OpenCode, lui, tire le binaire
officiel d'OpenCode (empreinte vérifiée) et installe les **modules actifs**
(`image/install.sh`) au build. `boilersuit start` et `restart` vérifient
et construisent cette image à chaque exécution : **la version épinglée par
le dépôt est toujours celle qui tourne**, même sur une machine déjà
installée — rien à reconstruire à la main après une réinstallation :

```bash
# L'image d'outillage — puis le mode nominal :
./boilersuit outillage build
./boilersuit runtime container
```

⚠️ L'ordre compte : `outillage build` s'exécute en mode `host` tant que
la préférence n'est pas enregistrée (elle ne peut pas se construire
depuis l'image qu'elle construit). `runtime container` enregistre le mode
pour ce checkout (`runtime` pour l'état, `runtime host` pour basculer
dans l'ancien mode) ; la variable `OPENCODE_PROJECT_RUNTIME=host|container`
reste le forçage par commande et prime sur l'enregistré.

Seule exception : la commande `runtime` s'exécute **toujours sur l'hôte**
avec un `python3` minimal (bibliothèque standard seule) — c'est elle qui
désactive le mode container quand il est cassé (docker absent, image
absente) ; elle ne peut donc pas dépendre de l'image.

#### Ancien mode `host` (historique, à éviter)

L'ancien mode `host` (CLI et runners en Python sur l'hôte) ne concerne
que le **développement de l'outil** : il ne dispense pas de Docker et
aucun cas d'installation nominale ne le justifie. Venvs et environnements
sans Docker : [INSTALL-dev.md](INSTALL-dev.md).

## 3. Premier démarrage

### 3.1 Démarrer une instance

```bash
./boilersuit start /chemin/absolu/du/projet
```

La commande crée l'instance (port, `HOME` isolé, `.env.d/<instance>.env`,
configuration OpenCode), démarre les deux runners, construit l'image
Docker au besoin (premier démarrage : plusieurs minutes), puis attend que
le serveur soit joignable.

À la fin :

```text
[OK] OpenCode est prêt.

  Projet  : /chemin/absolu/du/projet
  Serveur : http://127.0.0.1:4101
```

Le port varie selon les instances déjà présentes (base `4096`) : ne pas
le figer en dur.

Le serveur est accessible localement. Les routes `/api/*` exigent le
Basic auth `opencode:<mot-de-passe>` ; le mot de passe est celui de
`.env.d/<instance>.env` (`OPENCODE_PASSWORD`), généré automatiquement.

Si le **conteneur applicatif** du projet (service `app`) n'est pas en
marche, le démarrage se poursuit en **mode dégradé** avec un
avertissement : la session reste utilisable (git, fichiers) mais les
exécutions dans `app` (runner-app) sont indisponibles. Démarrer la stack
du projet pour revenir au mode nominal.

### 3.2 Connecter OpenCode Desktop

Avec le conteneur démarré :

```bash
./boilersuit pair /chemin/absolu/du/projet
```

Un lien d'appairage à usage unique est affiché : `boilersuit` propose de
l'ouvrir directement dans le navigateur par défaut (`y` pour accepter).
L'ouverture passe par `xdg-open` dans l'environnement de la commande
(mode host), puis en repli par le **démon d'ouverture** côté hôte
(`tools/urlrelayd.sh`, démarré avec la stack par `boilersuit start`) —
seul l'hôte peut lancer un navigateur.

Les sessions disposent de la même voie pour ouvrir une page au besoin :
la commande relais `boilersuit.web.open` (outil MCP `host_run`, déclarée
dans `host-runner/commands/open-url.yaml`, canal `url`).

Si l'ouverture échoue (session SSH, pas de navigateur, démon inactif),
les causes sont affichées et le lien reste disponible : le copier dans
OpenCode Desktop pour connecter le client à l'instance. Répéter
l'opération pour chaque projet.

## 4. Vérifications

```bash
./boilersuit diagnose /chemin/absolu/du/projet
```

`diagnose` contrôle Docker, le conteneur, le conteneur applicatif, le
serveur, le `HOME` de l'instance et les serveurs MCP du socle (les deux
runners). C'est la première commande à lancer en cas de problème.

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
✓ project-runner       connected
✓ host-runner          connected
```

## 5. Mises à jour

```bash
cd ~/opencode-boilersuit
git pull

# Reconfigurer une instance existante : AGENTS.md et config résolue se
# resynchronisent à l'amorçage (la surcharge opencode.surcharge.jsonc
# n'est jamais touchée).
./boilersuit restart /chemin/absolu/du/projet

# Après modification du Dockerfile ou mise à jour d'OpenCode
./boilersuit build /chemin/absolu/du/projet
./boilersuit restart /chemin/absolu/du/projet
```

La version d'OpenCode Server relève du développement de l'outil :
[INSTALL-dev.md](INSTALL-dev.md).

## 6. Désinstallation

```bash
# Supprimer une instance (jamais le projet source)
./boilersuit forget /chemin/absolu/du/projet

# Arrêter les autres instances
./boilersuit list
./boilersuit stop /chemin/absolu/du/projet

# Supprimer le dépôt et les images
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
| `env file … .env not found` | fichier déclaré dans un fragment (`compose.d`, module) absent | créer le fichier, ou retirer la déclaration du fragment |
| Le modèle ne s'authentie pas (401) | variables de fournisseurs absentes | `./boilersuit diagnose` (section « Variables ») ; § 1.3 |
| `permission denied` sur le socket Docker | utilisateur hors du groupe `docker` | ajouter au groupe, re-login |
| `docker est introuvable : impossible d'utiliser le mode container` | Docker absent de l'environnement d'exécution | installer Docker, ou `./boilersuit runtime host` (dev uniquement) |
| `Image d'outillage absente (opencode-outillage:latest)` | image non construite | `./boilersuit outillage build` (§ 2.2) |
| Un module reste « en attente » | dépendance non satisfaite | `boilersuit module check <projet>` détaille les causes ; `enable --cascade` les tire |
| Un module activé n'apparaît pas | config non régénérée ou instance non redémarrée | `boilersuit module generate <projet>` puis `restart` ; `build` si le module installe dans l'image |
| `Démarrage du runner MCP…` puis échec | mode `host` : venv absent ou Python < 3.13 (venvs : [INSTALL-dev.md](INSTALL-dev.md)) | § 2.2 |
| port déjà attribué inattendu | réservation conservée dans `opencode-home/.ports` | normal : `forget` libère le port |

Commandes Docker de diagnostic manuel (avec le bon environnement) :

```bash
docker compose --env-file .env.d/<instance>.env -p <projet Compose> ps
docker compose --env-file .env.d/<instance>.env -p <projet Compose> logs -f opencode
```

Le nom du projet Compose est `opencode-<nom>-<hash>` (affiché par
`boilersuit status`).

## 8. Rappels de sécurité

* `~/.config/opencode/*.env`, `.env.d/*.env` et `opencode-home/*`
  contiennent des secrets ou des données sensibles : ne jamais les
  versionner, ni les afficher.
* Le serveur OpenCode n'est destiné qu'à un usage **local** : ne pas
  exposer les ports hors de la machine.
* L'agent n'exécute jamais de commande libre sur l'hôte : seuls les
  alias pré-déclarés (`host-commands.yaml`, famille `boilersuit.*`) sont
  exécutés, sans shell, journalisés.
* L'isolation par conteneur est une isolation pratique, pas une sandbox
  de sécurité absolue.
