# OpenCode Desktop + Docker

Configuration locale permettant d'utiliser **OpenCode Desktop** comme interface graphique, avec le serveur OpenCode exécuté dans un conteneur Docker dédié à chaque projet.

Le script `opencode-project` permet de gérer plusieurs projets OpenCode **simultanément**, avec pour chaque projet :

* un conteneur Docker dédié ;
* un port HTTP dédié ;
* un répertoire `HOME` OpenCode dédié ;
* une authentification OAuth GitLab indépendante ;
* un projet source monté exclusivement dans son conteneur.

La configuration intègre deux serveurs MCP :

* **GitLab MCP** distant avec authentification OAuth ;
* **Thunderbird MCP** local permettant à OpenCode d'accéder aux emails, contacts et calendriers Thunderbird.

---

# Configuration

Environnement utilisé :

* Ubuntu 22.04
* Docker 29.7.2
* Docker Compose 5.5.0
* OpenCode Desktop
* OpenCode Server 2.0.29
* Thunderbird 140.7.1 ESR
* Thunderbird MCP 0.1.1

---

# Architecture

```text
                         Hôte Ubuntu
                              │
                 ┌────────────┴────────────┐
                 │                         │
          OpenCode Desktop          Thunderbird
                 │                         │
                 │ HTTP                    │ HTTP :45678
                 │                         │
                 ▼                         ▼
        ┌───────────────────┐      Extension Thunderbird
        │  OpenCode Docker  │             MCP
        │     instance 1    │
        └─────────┬─────────┘
                  │
                  ├── Projet A
                  ├── GitLab MCP
                  └── Thunderbird MCP


        ┌───────────────────┐
        │  OpenCode Docker  │
        │     instance 2    │
        └─────────┬─────────┘
                  │
                  ├── Projet B
                  ├── GitLab MCP
                  └── Thunderbird MCP
```

Chaque projet possède sa propre instance OpenCode.

Par exemple :

```text
/home/slavielle/workspace/refonte-stgs
        │
        ├── port 4101
        ├── HOME opencode-home/refonte-stgs-985d7c
        └── Compose project opencode-refonte-stgs-985d7c


/home/slavielle/workspace/selectour
        │
        ├── port 4755
        ├── HOME opencode-home/selectour-837b6c
        └── Compose project opencode-selectour-837b6c
```

Les instances peuvent fonctionner simultanément.

---

# Réseau

Les conteneurs utilisent :

```yaml
network_mode: host
```

Le serveur OpenCode écoute sur un port localhost propre à chaque instance.

Le réseau de l'hôte est utilisé notamment pour permettre au Thunderbird MCP d'accéder à l'extension Thunderbird via :

```text
127.0.0.1:45678
```

Le MCP Thunderbird fonctionne en **stdio** côté OpenCode et communique avec l'extension Thunderbird via HTTP.

---

# Isolation des projets

Chaque conteneur ne monte que le projet qui lui est associé.

Par exemple :

```text
/home/slavielle/workspace/refonte-stgs
```

est monté dans le conteneur de `refonte-stgs`.

Le conteneur de `refonte-stgs` ne monte pas automatiquement :

```text
/home/slavielle/workspace/selectour
```

Inversement, le conteneur de `selectour` ne monte pas automatiquement :

```text
/home/slavielle/workspace/refonte-stgs
```

Les projets sont donc isolés au niveau des volumes Docker.

---

# Fichiers

Arborescence du dépôt :

```text
~/opencode-docker/
├── compose.yaml
├── config/
│   ├── AGENTS.md
│   ├── opencode.jsonc
│   └── rules/
├── Dockerfile
├── .gitignore
├── README.md
├── opencode-project
├── opencode-home/
│   └── .gitkeep
└── skills/
```

Le répertoire `opencode-home` contient les données locales générées par les instances OpenCode.

Les répertoires d'instances sont créés automatiquement, par exemple :

```text
opencode-home/
├── refonte-stgs-985d7c/
└── selectour-837b6c/
```

Ils ne doivent pas être versionnés dans Git.

Le fichier :

```text
config/opencode.jsonc
```

est le **template de configuration OpenCode** versionné dans Git.

Lors de la création d'une nouvelle instance, ce template est copié dans le `HOME` propre au projet.

---

# Configuration OpenCode

Le fichier versionné :

```text
config/opencode.jsonc
```

contient la configuration commune aux instances.

Exemple :

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "gitlab": {
      "type": "remote",
      "url": "https://gitlab.makina-corpus.net/api/v4/mcp",
      "oauth": {
        "callback_port": 19876
      }
    },

    "thunderbird": {
      "type": "local",
      "command": [
        "/opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64"
      ]
    }
  }
}
```

Le fichier est copié dans le répertoire de configuration de chaque instance :

```text
opencode-home/<projet>-<hash>/.config/opencode/opencode.jsonc
```

Le fichier du projet est donc une copie locale du template et n'est pas versionné.

---

# Règles thématiques (`config/rules/`)

Le noyau d'instructions des agents, `config/AGENTS.md`, ne contient que le
mécanisme. Les règles elles-mêmes sont découpées, un thème par fichier,
dans `config/rules/` :

```text
config/
├── AGENTS.md          noyau commun
├── opencode.jsonc     template de configuration (liste les règles actives)
└── rules/
    ├── repertoire-agent.md   répertoire agent/ du projet
    ├── contexte-projet.md    contexte projet (project-context.yaml)
    ├── session-gitlab.md     ouverture de session et ticket GitLab
    ├── choix-outils.md       choix de l'outil / MCP
    ├── worktrees.md          worktrees et essais verrouillés
    ├── commits.md            approbation des commits
    └── style-doc.md          style et lisibilité des contenus documentaires
```

Ces fichiers sont chargés en complément du noyau par le champ
`instructions` du `opencode.jsonc` de chaque instance :

```jsonc
{
  "instructions": [
    "~/.config/opencode/rules/contexte-projet.md",
    "~/.config/opencode/rules/session-gitlab.md"
  ]
}
```

- **Seules les règles listées s'appliquent** : chaque instance décide des
  règles applicables en éditant sa propre copie de `opencode.jsonc`
  (`opencode-home/<id>/.config/opencode/`). Le template liste toutes les
  règles ; on retire celles qui ne concernent pas le projet.
- Les chemins passent par `~/` (résolu depuis `$HOME`, propre à chaque
  instance) : un chemin relatif serait résolu depuis le workspace du
  projet, pas depuis le répertoire de configuration.
- `opencode-project start|restart|sync` resynchronise `AGENTS.md` et
  `rules/` depuis le template, mais ne touche jamais au `opencode.jsonc`
  local de l'instance ni à `project-context.yaml`.
- OpenCode recharge automatiquement un fichier d'instructions modifié :
  un changement de synchro s'applique aux sessions en cours sans
  redémarrage.

---

# Identification des instances

Le script calcule un hash court à partir du chemin absolu du projet.

Par exemple :

```text
/home/slavielle/workspace/refonte-stgs
```

devient :

```text
refonte-stgs-985d7c
```

Ce nom est utilisé pour :

* le répertoire `HOME` OpenCode ;
* le nom du projet Docker Compose.

Cela permet notamment d'éviter les collisions lorsque deux projets ont le même nom mais se trouvent dans des répertoires différents.

---

# Ports

Chaque instance OpenCode possède son propre port.

Le port de base est :

```text
4096
```

Si ce port est déjà utilisé, le script recherche automatiquement le prochain port disponible.

Les réservations sont conservées dans :

```text
opencode-home/.ports
```

Exemple :

```text
/home/slavielle/workspace/refonte-stgs 4101
/home/slavielle/workspace/selectour 4755
```

Le fichier `.ports` est local et ne doit pas être versionné.

Une instance conserve sa réservation de port lorsqu'elle est arrêtée.

Le port est libéré uniquement lorsque l'instance est supprimée avec :

```bash
./opencode-project forget /chemin/du/projet
```

---

# `.env`

Le fichier `.env` est généré automatiquement par `opencode-project`.

Il contient notamment :

```text
UID=1000
GID=1000
OPENCODE_PROJECT=/home/slavielle/workspace/mon-projet
OPENCODE_PORT=4096
OPENCODE_HOME=/home/slavielle/opencode-docker/opencode-home/mon-projet-xxxxxx
```

Le fichier `.env` est utilisé comme configuration temporaire pour les commandes Docker Compose.

Il est réécrit à chaque invocation du script avec le projet courant.

Il ne doit jamais être versionné dans Git.

---

# Dockerfile

L'image OpenCode est construite localement à partir de Debian Bookworm Slim.

Cette approche est utilisée car le binaire Linux du Thunderbird MCP nécessite un environnement compatible **glibc**.

Le Dockerfile installe OpenCode Server 2.0.29 via le binaire du paquet npm versionné `@opencode/cli-linux-x64` :

```dockerfile
FROM debian:bookworm-slim

ARG OPENCODE_VERSION=2.0.29

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       curl \
       git \
       bash \
       openssh-client \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends \
       nodejs \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL \
      "https://registry.npmjs.org/@opencode/cli-linux-x64/-/cli-linux-x64-${OPENCODE_VERSION}.tgz" \
      -o /tmp/opencode-cli.tgz \
    && mkdir -p /tmp/opencode-cli \
    && tar -xzf /tmp/opencode-cli.tgz -C /tmp/opencode-cli \
    && install -m 0755 /tmp/opencode-cli/package/bin/opencode /usr/local/bin/opencode \
    && rm -rf /tmp/opencode-cli /tmp/opencode-cli.tgz \
    && opencode --version

USER 1000:1000

WORKDIR /workspace

CMD ["opencode", "serve", "--hostname", "0.0.0.0", "--port", "4096"]
```

Le port et le projet réellement utilisés sont fournis par `compose.yaml` et `opencode-project`.

---

# Compose

Le fichier `compose.yaml` définit une instance OpenCode générique.

Les paramètres spécifiques au projet sont injectés par `.env`.

Principaux éléments :

```yaml
services:
  opencode:
    build:
      context: .
      dockerfile: Dockerfile

    user: "${UID}:${GID}"

    environment:
      HOME: /tmp/opencode-home

    network_mode: host

    command:
      - opencode
      - serve
      - --hostname
      - 0.0.0.0
      - --port
      - "${OPENCODE_PORT}"
```

Le projet courant est monté à son emplacement d'origine :

```yaml
- ${OPENCODE_PROJECT}:${OPENCODE_PROJECT}
```

Le `HOME` propre à l'instance est monté sous :

```text
/tmp/opencode-home
```

Le répertoire utilisé sur l'hôte est déterminé par :

```text
OPENCODE_HOME
```

Les skills sont montés depuis :

```text
./skills
```

Le Thunderbird MCP est monté en lecture seule :

```text
${HOME}/thunderbird-mcp:/opt/thunderbird-mcp:ro
```

Le fichier d'authentification Thunderbird MCP est également monté en lecture seule :

```text
${HOME}/.thunderbird-mcp-auth:/tmp/opencode-home/.thunderbird-mcp-auth:ro
```

Le conteneur utilise :

```yaml
security_opt:
  - no-new-privileges:true
```

---

# Thunderbird MCP

Le Thunderbird MCP permet à OpenCode d'accéder à Thunderbird via un serveur MCP local.

Architecture :

```text
OpenCode
   │
   │ stdio
   ▼
thunderbird-mcp-linux-x86_64
   │
   │ HTTP :45678
   ▼
Extension Thunderbird MCP
   │
   ▼
Thunderbird
```

Le binaire est installé sur l'hôte :

```text
~/thunderbird-mcp/thunderbird-mcp-linux-x86_64
```

Il est monté dans le conteneur sous :

```text
/opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64
```

Le fichier d'authentification est situé sur l'hôte :

```text
~/.thunderbird-mcp-auth
```

Il est monté dans le conteneur sous :

```text
/tmp/opencode-home/.thunderbird-mcp-auth
```

Le fichier contient un secret d'authentification et ne doit jamais être versionné.

Ne jamais afficher son contenu avec `cat` ou une commande équivalente.

---

# Installation Thunderbird MCP

L'extension MCP Server doit être installée et active dans Thunderbird.

Le binaire doit être disponible :

```bash
ls -l ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64
```

Le fichier d'authentification doit également exister :

```bash
ls -l ~/.thunderbird-mcp-auth
```

Ne pas afficher le contenu du fichier d'authentification.

---

# Gestion des projets

Le script `opencode-project` est l'interface principale pour gérer les instances OpenCode.

La syntaxe générale est :

```bash
./opencode-project <commande> <projet>
```

Le chemin du projet est obligatoire.

Commandes disponibles :

```text
start
stop
restart
status
diagnose
reset-auth
forget
```

---

# Démarrer un projet

```bash
./opencode-project start /home/slavielle/workspace/refonte-stgs
```

Le script :

1. vérifie que le projet existe ;
2. détermine son port ;
3. détermine son `HOME` isolé ;
4. génère `.env` ;
5. initialise la configuration OpenCode si nécessaire ;
6. démarre le conteneur ;
7. attend que le serveur OpenCode soit disponible ;
8. vérifie le MCP GitLab ;
9. lance automatiquement OAuth GitLab si nécessaire.

Si le MCP GitLab n'est pas authentifié, OpenCode affiche l'URL d'autorisation OAuth.

Après authentification, le script vérifie automatiquement que le MCP GitLab est connecté.

Il n'est pas nécessaire de redémarrer manuellement le conteneur après une authentification réussie.

---

# Plusieurs projets simultanément

Plusieurs projets peuvent être démarrés simultanément.

Par exemple :

```bash
./opencode-project start /home/slavielle/workspace/refonte-stgs
```

puis :

```bash
./opencode-project start /home/slavielle/workspace/selectour
```

Chaque instance possède :

* son propre conteneur ;
* son propre nom Compose ;
* son propre port ;
* son propre `HOME` ;
* son propre état OAuth GitLab.

Exemple :

```text
refonte-stgs
    port 4101
    HOME opencode-home/refonte-stgs-985d7c

selectour
    port 4755
    HOME opencode-home/selectour-837b6c
```

Les credentials OAuth ne sont pas partagés entre les projets.

---

# Arrêter un projet

```bash
./opencode-project stop /home/slavielle/workspace/refonte-stgs
```

La commande arrête le conteneur avec :

```text
docker compose stop
```

L'instance n'est pas supprimée.

Sont conservés :

* le HOME OpenCode ;
* les credentials OAuth ;
* la configuration ;
* la réservation du port ;
* le projet Compose.

Le projet peut donc être redémarré ultérieurement avec :

```bash
./opencode-project start /home/slavielle/workspace/refonte-stgs
```

---

# Redémarrer un projet

```bash
./opencode-project restart /home/slavielle/workspace/refonte-stgs
```

La commande redémarre le conteneur puis vérifie :

* le serveur OpenCode ;
* le MCP GitLab ;
* la connexion MCP.

---

# Vérifier l'état

```bash
./opencode-project status /home/slavielle/workspace/refonte-stgs
```

La commande affiche :

* le projet ;
* le conteneur ;
* son état ;
* l'état du serveur ;
* l'état des MCP.

Exemple :

```text
========================================
          OpenCode Docker
========================================

Projet : /home/slavielle/workspace/refonte-stgs

[OK] Container : RUNNING
[OK] Serveur : UP

========================================
                 MCP
========================================

●  ✓ gitlab connected (OAuth)
       https://gitlab.makina-corpus.net/api/v4/mcp

●  ✓ thunderbird connected
       /opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64
```

---

# Diagnostic

La commande `diagnose` permet de vérifier l'état d'une instance sans modifier sa configuration.

```bash
./opencode-project diagnose /home/slavielle/workspace/refonte-stgs
```

Elle vérifie notamment :

* Docker ;
* le conteneur ;
* le serveur OpenCode ;
* le `HOME` OpenCode ;
* la présence du fichier OAuth ;
* l'authentification GitLab ;
* la connexion MCP GitLab ;
* la connexion Thunderbird MCP.

Cette commande est recommandée en premier en cas de problème.

---

# Réinitialisation OAuth GitLab

La commande :

```bash
./opencode-project reset-auth /home/slavielle/workspace/refonte-stgs
```

permet de réinitialiser l'authentification OAuth GitLab d'une instance.

La commande :

1. démarre l'instance si nécessaire ;
2. déconnecte le MCP GitLab ;
3. supprime les informations d'authentification OAuth ;
4. relance le processus OAuth ;
5. vérifie automatiquement la connexion MCP.

Les informations OAuth sont stockées dans le `HOME` propre à l'instance, dans la base SQLite d'OpenCode :

```text
.local/share/opencode/opencode.db
```

Le chemin complet sur l'hôte ressemble à :

```text
opencode-home/refonte-stgs-985d7c/.local/share/opencode/opencode.db
```

Cette base est sensible et ne doit jamais être versionnée.

---

# Oublier une instance

La commande `forget` supprime complètement **l'instance OpenCode**, sans supprimer le projet source.

```bash
./opencode-project forget /home/slavielle/workspace/refonte-stgs
```

Une confirmation explicite est demandée avant suppression.

La commande supprime :

* le conteneur Docker ;
* le projet Compose associé ;
* le `HOME` OpenCode de l'instance ;
* la réservation du port.

Elle ne supprime **jamais** :

```text
/home/slavielle/workspace/refonte-stgs
```

Le projet source reste donc intact.

Après `forget`, un nouveau :

```bash
./opencode-project start /home/slavielle/workspace/refonte-stgs
```

recréera une nouvelle instance OpenCode.

Une nouvelle authentification OAuth GitLab pourra alors être nécessaire.

---

# Cycle de vie

Les commandes ont les rôles suivants :

```text
start
  │
  ├── crée l'instance si nécessaire
  └── démarre OpenCode

stop
  │
  └── arrête l'instance sans supprimer son état

restart
  │
  └── redémarre l'instance

status
  │
  └── affiche son état

diagnose
  │
  └── vérifie son état détaillé

reset-auth
  │
  └── réinitialise OAuth GitLab

forget
  │
  └── supprime complètement l'instance
```

La distinction importante est :

```text
stop   = temporaire
forget = destructif pour l'instance
```

`forget` ne supprime jamais le projet source.

---

# Worktrees et essais verrouillés

Chaque projet peut être travaillé en parallèle par plusieurs sessions
OpenCode via des worktrees git, sans jamais toucher à la stack Docker du
projet applicatif :

```text
<projet>/.worktrees/<feature>     worktree git (branche <feature>)
<projet>/.worktrees/.webtest.lock verrou d'essai (owner, jeton, horodatage)
<projet>/.worktrees/.webroot-backup
                                  sauvegarde du point d'entrée pendant un essai
```

`.worktrees/` est exclu du suivi git via `.git/info/exclude` (local, aucun
commit). La stack applicative (compose, Dockerfile, config) n'est jamais
modifiée : seul le code de la feature est basculé dans le répertoire
principal pendant la fenêtre d'essai.

## Mécanisme d'activation

Deux modes, sélectionnés par `mode=` dans `opencode-home/<id>/worktree.conf` :

- **`checkout` (défaut)** : `git checkout --detach <sha du worktree>` dans
  l'arbre principal ; `restore` revient à la branche/SHA d'origine. Le
  contenu non tracké (core, vendor, settings…) reste en place — adapté aux
  docroots mixtes comme STGS où `public/` est en partie hors git. **Seul
  le code commité du worktree est testé** : committez avant `activate`.
- **`symlink`** : le point d'entrée (`public/` par défaut) est renommé en
  `.worktrees/.webroot-backup/` et remplacé par un lien vers le worktree.
  Nécessite un docroot complet dans le worktree.

Créez les worktrees **côté hôte** (`worktree add` ou `git worktree add`
depuis une session) : créés depuis le conteneur `app`, leur `gitdir` est
invalide côté hôte (`/var/www/...` au lieu du chemin hôte).

## Commandes

```text
worktree add <repo> <branche> [répertoire] [--base <réf>]
                                crée <repo>/.worktrees/<répertoire> sur la
                                branche (défaut : répertoire = branche avec
                                '/' → '-', ex. v2/1234-fix-login →
                                .worktrees/v2-1234-fix-login). --base <réf>
                                fixe le point de départ de la nouvelle branche
                                (main-v2, origin/main, un SHA…) ; sinon HEAD
                                courant du dépôt principal
worktree list <repo>            liste les worktrees et l'état du verrou
worktree remove <repo> <nom>    supprime un worktree (refusé si essai en cours)

worktree reserve <repo> --owner <session>
                                prend le verrou, retourne un jeton
worktree activate <repo> <nom> --token <jeton>
                                le code commité du worktree <nom> est reporté
                                dans le répertoire principal (<nom> = nom du
                                répertoire, ex. v2-1234-fix-login)
worktree restore <repo> --token <jeton>
                                remet le webroot à l'état initial
worktree release <repo> --token <jeton>
                                libère le verrou (après restore)
worktree status <repo>          état du verrou et du point d'entrée
worktree force <repo> --owner <session>
                                reprend la main sur un verrou PÉRIMÉ (> 30 min)
```

## Protocole d'essai

```text
reserve → activate → tests → restore → release
```

- Un seul essai à la fois par projet (BDD et web partagés).
- **Committez avant `activate`** : seul le code commité est testé ; pendant
  la fenêtre, les tests s'exécutent depuis la racine (le code de la feature
  y est déjà).
- Si le verrou est `OCCUPÉ` : attendre, ou s'arrêter en le signalant.
- Toute commande qui exécute ou compile le code modifié (tests, drush,
  lint, build, migrations, Playwright) requiert le verrou ; les lectures
  et opérations git restent libres.
- Les agents utilisent les tools MCP `project-runner.webtest` et
  `project-runner.run` (flags `requires_lock` / `token`) — voir
  `config/rules/worktrees.md`.
- `force` n'est toléré que sur un verrou périmé (agent crashé).

## Remarques

- Point d'entrée (mode `symlink`) : `public/` par défaut ; surcharger via
  `entry_points=<liste>` dans `opencode-home/<id>/worktree.conf`.
- Un reset de cache (`drush cr` ou `vendor/bin/drush cr`) est tenté
  automatiquement à l'activation et à la restauration.
- En cas de crash pendant l'activation, `restore` (ou `force`) remet
  l'état initial (branche/SHA enregistrés en mode `checkout`, backup
  `.webroot-backup` en mode `symlink`).

---

# Contexte projet

Chaque instance OpenCode peut disposer d'un contexte projet structuré
(`project-context.yaml`) décrivant les informations importantes du projet :

- nom et description ;
- URLs des environnements ;
- dépôt GitLab et identifiants du projet ;
- intervenants ;
- conventions techniques.

La validation est déterministe et repose sur un schéma de référence
(`project-context.schema.yaml`) qui distingue les informations obligatoires
des recommandées.

## Fichiers

```text
config/
├── project-context.schema.yaml       # modèle de référence (commun)
└── project-context.example.yaml      # squelette commenté

opencode-home/
└── <instance>/
    └── .config/
        └── opencode/
            ├── project-context.yaml        # contexte propre au projet
            ├── project-context.schema.yaml # copie synchronisée
            ├── project-context.example.yaml# squelette de référence
            └── project-context.status      # état validé (généré)
```

## Initialisation

Le squelette est créé automatiquement à la première commande `start`,
`restart` ou `sync`, **uniquement si** le fichier n'existe pas encore.

Les données propres au projet ne sont jamais écrasées par une synchronisation.

## Validation

```bash
./opencode-project validate-context /home/slavielle/workspace/selectour
```

Codes de sortie :

- `0` — contexte complet (avertissements éventuels sur éléments recommandés) ;
- `1` — contexte incomplet (information obligatoire manquante) ;
- `2` — contexte absent ;
- `3` — YAML illisible ou erreur interne.

Le fichier `project-context.status` est régénéré à chaque `start`, `restart`,
`sync` et `validate-context`.

## Cycle de vie au démarrage

À chaque `start` ou `restart`, l'état du contexte est affiché **avant**
le démarrage du conteneur :

```text
Projet : /home/slavielle/workspace/selectour

Contexte projet :
✓ valide

[INFO] Démarrage du runner MCP...
```

Un contexte absent ou incomplet n'interrompt jamais le démarrage.

## Agent OpenCode

L'agent lit l'état validé (`project-context.status`) et le contexte structuré
(`project-context.yaml`) au début de chaque session.

Il ne juge jamais lui-même la complétude du fichier : il se fie à l'état
généré par `opencode-project`.

---

# OpenCode Desktop

Le serveur OpenCode de chaque instance est accessible sur son port dédié.

Par exemple :

```text
refonte-stgs
http://127.0.0.1:4101
```

et :

```text
selectour
http://127.0.0.1:4755
```

OpenCode Desktop doit être configuré pour utiliser le serveur correspondant au projet que l'on souhaite utiliser.

Le port est déterminé automatiquement par `opencode-project`.

Il ne faut donc pas supposer que le serveur écoute toujours sur `4096`.

Le port `4096` est uniquement le port de base utilisé lors de l'allocation.

---

# Vérifications

## Santé du serveur

Pour une instance donnée :

```bash
curl -s -u "opencode:$OPENCODE_PASSWORD" http://127.0.0.1:4101/api/info
```

Adapter le port au projet concerné. Le mot de passe est celui défini dans
`.env.d/<instance>.env` (`OPENCODE_PASSWORD`).

Réponse attendue :

```json
{"version":"2.0.29","pid":123,"urls":["http://127.0.0.1:4101"],"paths":{"tmp":"/tmp/opencode"},"capabilities":{"persistentPty":true}}
```

Le contrôle simple `curl -s http://127.0.0.1:<port>/` (UI web) répond `200`
sans authentification ; les routes `/api/*` exigent le Basic auth
`opencode:<password>`.

---

## Utilisateur du conteneur

```bash
docker compose exec opencode id
```

Résultat attendu :

```text
uid=1000 gid=1000 groups=1000
```

Lorsqu'une instance spécifique est manipulée manuellement avec Docker Compose, utiliser le même projet Compose que celui affiché par `opencode-project`.

Dans l'utilisation courante, il est préférable d'utiliser `opencode-project`.

---

## Répertoire courant

```bash
docker compose exec opencode pwd
```

Le résultat doit correspondre au projet monté dans l'instance.

---

## MCP

```bash
docker compose exec opencode opencode mcp list
```

Résultat attendu :

```text
●  ✓ gitlab connected (OAuth)
       https://gitlab.makina-corpus.net/api/v4/mcp

●  ✓ thunderbird connected
       /opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64
```

---

## Binaire Thunderbird MCP

```bash
docker compose exec -T opencode \
  sh -c 'ls -l /opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64'
```

---

## Authentification Thunderbird MCP

Vérifier uniquement l'existence du fichier :

```bash
docker compose exec -T opencode \
  sh -c 'ls -l /tmp/opencode-home/.thunderbird-mcp-auth'
```

Ne pas utiliser `cat` ou une commande équivalente sur ce fichier.

---

# Commandes Docker utiles

Les commandes Docker Compose restent disponibles pour le diagnostic manuel.

Cependant, comme chaque instance possède son propre nom de projet Compose, il est préférable d'utiliser `opencode-project`.

Commandes génériques :

```bash
docker compose ps
```

```bash
docker compose logs -f opencode
```

```bash
docker compose build opencode
```

```bash
docker compose up -d --build
```

```bash
docker compose down
```

Pour une instance donnée, le nom du projet Compose est calculé à partir du nom du projet et du hash de son chemin.

Exemple :

```text
opencode-refonte-stgs-985d7c
```

---

# Rebuild de l'image

Après une modification du `Dockerfile` ou une mise à jour d'OpenCode :

```bash
docker compose build opencode
```

Puis reconstruire et démarrer l'instance concernée avec :

```bash
./opencode-project start /home/slavielle/workspace/mon-projet
```

Le script utilise le même fichier `compose.yaml` pour toutes les instances.

---

# GitLab MCP

Le serveur MCP GitLab utilisé est :

```text
https://gitlab.makina-corpus.net/api/v4/mcp
```

Il est configuré comme serveur MCP distant :

```jsonc
"gitlab": {
  "type": "remote",
  "url": "https://gitlab.makina-corpus.net/api/v4/mcp",
  "oauth": {
    "callback_port": 19876
  }
}
```

L'authentification est gérée par OpenCode.

Pour vérifier son état :

```bash
./opencode-project status /home/slavielle/workspace/refonte-stgs
```

ou :

```bash
./opencode-project diagnose /home/slavielle/workspace/refonte-stgs
```

Une authentification manuelle peut également être déclenchée directement par OpenCode :

```bash
docker compose exec opencode opencode mcp auth gitlab
```

La commande `reset-auth` du script est préférable lorsqu'il est nécessaire de réinitialiser complètement l'état OAuth d'une instance.

---

# MCP Thunderbird

Le serveur Thunderbird est déclaré comme MCP local :

```jsonc
"thunderbird": {
  "type": "local",
  "command": [
    "/opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64"
  ]
}
```

Le binaire est fourni au conteneur par :

```yaml
- ${HOME}/thunderbird-mcp:/opt/thunderbird-mcp:ro
```

Le fichier d'authentification est fourni par :

```yaml
- ${HOME}/.thunderbird-mcp-auth:/tmp/opencode-home/.thunderbird-mcp-auth:ro
```

Les deux montages sont en lecture seule.

---

# Sécurité

L'objectif de cette configuration est de fournir une isolation pratique pour un usage local. Elle ne constitue pas une sandbox de sécurité absolue.

Les principales mesures d'isolation sont :

* chaque projet dispose de son propre conteneur ;
* seul le projet courant est monté ;
* le `$HOME` complet de l'utilisateur n'est pas monté ;
* le conteneur utilise l'UID/GID de l'utilisateur ;
* `no-new-privileges` est activé ;
* le serveur OpenCode est accessible localement ;
* le binaire Thunderbird MCP est monté en lecture seule ;
* le secret Thunderbird MCP est monté en lecture seule ;
* les credentials OAuth GitLab sont propres à chaque instance ;
* les données d'instance sont séparées par projet.

Le fichier :

```text
~/.thunderbird-mcp-auth
```

est un secret d'authentification et doit rester strictement privé.

Les fichiers OAuth OpenCode situés dans les `HOME` d'instance sont également sensibles.

---

# Git et fichiers locaux

Les fichiers de configuration et de code du projet sont versionnés.

Les données générées localement par les instances OpenCode ne doivent pas être versionnées.

Le `.gitignore` ignore notamment :

```gitignore
# OpenCode - données locales / runtime
opencode-home/*
!opencode-home/.gitkeep

# Configuration locale
.env

# IDE
.idea/

# OS
.DS_Store
Thumbs.db

# Logs
*.log

# Temporary files
*.tmp
*.temp
```

À versionner notamment :

```text
compose.yaml
Dockerfile
README.md
.gitignore
opencode-project
config/opencode.jsonc
skills/
```

À ne pas versionner :

```text
.env
opencode-home/*
```

à l'exception de :

```text
opencode-home/.gitkeep
```

Le fichier :

```text
~/.thunderbird-mcp-auth
```

est situé en dehors du dépôt et ne doit jamais être copié dans celui-ci.

Le répertoire :

```text
~/thunderbird-mcp/
```

est également situé en dehors du dépôt.

---

# Workflow normal

Pour démarrer un projet :

```bash
./opencode-project start /home/slavielle/workspace/mon-projet
```

Le script :

```text
Projet
  │
  ▼
Calcul du hash
  │
  ├── HOME dédié
  ├── port dédié
  └── projet Compose dédié
  │
  ▼
Conteneur OpenCode
  │
  ├── Projet courant
  ├── GitLab MCP
  └── Thunderbird MCP
  │
  ▼
OpenCode Desktop
```

Pour arrêter :

```bash
./opencode-project stop /home/slavielle/workspace/mon-projet
```

Pour redémarrer :

```bash
./opencode-project restart /home/slavielle/workspace/mon-projet
```

Pour vérifier :

```bash
./opencode-project status /home/slavielle/workspace/mon-projet
```

Pour diagnostiquer :

```bash
./opencode-project diagnose /home/slavielle/workspace/mon-projet
```

Pour réinitialiser OAuth GitLab :

```bash
./opencode-project reset-auth /home/slavielle/workspace/mon-projet
```

Pour supprimer l'instance OpenCode tout en conservant le projet source :

```bash
./opencode-project forget /home/slavielle/workspace/mon-projet
```

---

# État actuel

OpenCode Server :

```text
2.0.29
```

Base de l'image Docker :

```text
Debian Bookworm Slim
```

Thunderbird :

```text
140.7.1 ESR
```

Thunderbird MCP :

```text
0.1.1
```

MCP configurés :

```text
GitLab
Thunderbird
```

Port de base :

```text
4096
```

Port Thunderbird MCP :

```text
45678
```

Callback OAuth GitLab :

```text
19876
```

Les ports OpenCode sont attribués automatiquement à partir du port de base et conservés dans :

```text
opencode-home/.ports
```

Plusieurs instances OpenCode peuvent fonctionner simultanément.

---
