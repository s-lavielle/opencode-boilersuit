# OpenCode Desktop + Docker

Configuration locale permettant d'utiliser **OpenCode Desktop** comme interface graphique, avec le serveur OpenCode exécuté dans un conteneur Docker limité au projet courant.

Le projet courant est passé explicitement au script `opencode-project`. Un seul projet est monté dans le conteneur à la fois.

La configuration intègre deux serveurs MCP :

- **GitLab MCP** distant avec authentification OAuth ;
- **Thunderbird MCP** local permettant à OpenCode d'accéder aux emails, contacts et calendriers Thunderbird.

---

## Configuration

- Ubuntu 22.04
- Docker 29.7.2
- Docker Compose 5.5.0
- OpenCode Desktop
- OpenCode Server 1.18.18
- Thunderbird 140.7.1 ESR
- Thunderbird MCP 0.1.1

---

## Architecture

    Hôte Ubuntu
         │
         │
    ┌────▼─────────────┐
    │ OpenCode Desktop │
    └────┬─────────────┘
         │
         │ http://127.0.0.1:4096
         ▼
    ┌────────────────────┐
    │  OpenCode Server   │
    │      Docker        │
    └─────────┬──────────┘
              │
       ┌──────┴───────┐
       │              │
       ▼              ▼
    Projet         MCP GitLab
    courant        distant / OAuth
       │
       ▼
    Thunderbird MCP
       │
       │ stdio
       │
       │ HTTP :45678
       ▼
    Extension Thunderbird
       │
       ▼
    Emails / Contacts / Calendrier

Le serveur OpenCode écoute sur le port `4096`.

Le conteneur utilise le réseau de l'hôte :

    network_mode: host

Cela permet notamment :

- l'accès local au serveur OpenCode ;
- le fonctionnement de l'authentification OAuth GitLab ;
- l'accès du Thunderbird MCP à l'extension Thunderbird sur `127.0.0.1:45678`.

Le Thunderbird MCP fonctionne en **stdio** côté OpenCode et communique avec l'extension Thunderbird via HTTP sur le port `45678`.

---

# Fichiers

    ~/opencode-docker/
    ├── compose.yaml
    ├── Dockerfile
    ├── .env
    ├── .gitignore
    ├── README.md
    ├── opencode-project
    ├── opencode-home/
    │   └── .config/
    │       └── opencode/
    │           └── opencode.jsonc
    └── skills/

Le répertoire Thunderbird MCP est installé séparément sur l'hôte :

    ~/thunderbird-mcp/
    ├── mcp-server.xpi
    └── thunderbird-mcp-linux-x86_64

Le fichier d'authentification Thunderbird MCP est situé **en dehors du projet Docker** :

    ~/.thunderbird-mcp-auth

Ce fichier contient le jeton d'authentification utilisé par Thunderbird MCP.

Il est monté en lecture seule dans le conteneur sous :

    /tmp/opencode-home/.thunderbird-mcp-auth

Le fichier `~/.thunderbird-mcp-auth` est un secret et **ne doit jamais être versionné, copié dans `opencode-home` ou affiché publiquement**.

---

# `.env`

Le projet courant est défini par `OPENCODE_PROJECT`.

Exemple :

    UID=1000
    GID=1000
    OPENCODE_PROJECT=/home/slavielle/workspace/mon-projet

Le fichier `.env` est généré automatiquement par `opencode-project`.

Il ne doit pas être versionné dans Git.

---

# Dockerfile

L'image OpenCode est construite localement à partir de Debian.

Cette approche est utilisée car le binaire Linux du Thunderbird MCP nécessite un environnement compatible **glibc**.

L'image Docker officielle OpenCode utilisée précédemment était basée sur Alpine/musl. Le binaire Thunderbird MCP ne pouvait pas être exécuté correctement dans cet environnement.

Le `Dockerfile` installe donc OpenCode Server 1.18.18 dans une image Debian Bookworm Slim.

    FROM debian:bookworm-slim

    ARG OPENCODE_VERSION=1.18.18

    RUN apt-get update \
        && apt-get install -y --no-install-recommends \
           ca-certificates \
           curl \
           git \
           bash \
           openssh-client \
        && rm -rf /var/lib/apt/lists/*

    # Installation du binaire OpenCode 1.18.18 pour Linux x64/glibc.
    RUN curl -fsSL \
        "https://github.com/anomalyco/opencode/releases/download/v${OPENCODE_VERSION}/opencode-linux-x64.tar.gz" \
        | tar -xz -C /usr/local/bin \
        && chmod +x /usr/local/bin/opencode

    USER 1000:1000

    WORKDIR /workspace

    CMD ["opencode", "serve", "--hostname", "0.0.0.0", "--port", "4096"]

---

# `compose.yaml`

Configuration actuelle :

    services:
      opencode:
        build:
          context: .
          dockerfile: Dockerfile

        user: "${UID}:${GID}"

        environment:
          HOME: /tmp/opencode-home

        # Permet au conteneur d'utiliser directement le réseau de l'hôte.
        # Cela permet notamment à Thunderbird MCP d'accéder à
        # l'extension Thunderbird sur 127.0.0.1:45678.
        network_mode: host

        volumes:
          # Projet utilisé par OpenCode
          - ${OPENCODE_PROJECT}:${OPENCODE_PROJECT}

          # Données/configuration persistantes d'OpenCode.
          # Ce répertoire ne contient pas le token Thunderbird MCP.
          - ./opencode-home:/tmp/opencode-home

          # Skills OpenCode
          - ./skills:/root/.config/opencode/skills

          # Thunderbird MCP : binaire MCP disponible dans le conteneur.
          # Lecture seule : le conteneur ne peut pas modifier le binaire.
          - ${HOME}/thunderbird-mcp:/opt/thunderbird-mcp:ro

          # Thunderbird MCP : fichier d'authentification situé sur l'hôte.
          # Il est volontairement conservé en dehors du projet Docker.
          # Lecture seule dans le conteneur.
          - ${HOME}/.thunderbird-mcp-auth:/tmp/opencode-home/.thunderbird-mcp-auth:ro

        working_dir: ${OPENCODE_PROJECT}

        security_opt:
          - no-new-privileges:true

Le projet courant est monté à son emplacement d'origine dans le conteneur.

Le répertoire `opencode-home` est monté afin de conserver la configuration et les données persistantes d'OpenCode entre les redémarrages du conteneur.

Le fichier `~/.thunderbird-mcp-auth` est monté séparément. Il ne fait pas partie du répertoire `opencode-home`.

Les deux ressources Thunderbird MCP sont montées en lecture seule.

---

# Gestion du projet et du conteneur

Le script `opencode-project` permet de gérer OpenCode pour un projet donné.

Le chemin du projet est **obligatoire**.

## Démarrer OpenCode

    ./opencode-project start /home/slavielle/workspace/mon-projet

Le script :

1. vérifie que le projet existe ;
2. met à jour `.env` avec le chemin fourni ;
3. démarre le conteneur s'il n'est pas déjà démarré ;
4. attend que le serveur OpenCode réponde ;
5. vérifie la connexion au MCP GitLab ;
6. déclenche l'authentification OAuth GitLab si nécessaire ;
7. recharge OpenCode après authentification si nécessaire.

Le MCP Thunderbird est chargé automatiquement par OpenCode à partir de sa configuration MCP.

Exemple :

    ./opencode-project start /home/slavielle/workspace/refonte-stgs

Résultat attendu :

    [INFO] Projet : /home/slavielle/workspace/refonte-stgs
    [INFO] Démarrage du container OpenCode...
    [OK] Container démarré.
    [INFO] Attente du serveur OpenCode...
    [OK] Serveur OpenCode disponible sur le port 4096.
    [INFO] Vérification du MCP GitLab...
    [OK] MCP GitLab connecté.

    [OK] OpenCode est prêt.

      Projet  : /home/slavielle/workspace/refonte-stgs
      Serveur : http://127.0.0.1:4096

---

## Arrêter OpenCode

    ./opencode-project stop /home/slavielle/workspace/mon-projet

Le conteneur est arrêté avec :

    docker compose stop

Il n'est pas supprimé.

---

## Redémarrer OpenCode

    ./opencode-project restart /home/slavielle/workspace/mon-projet

Le conteneur est redémarré puis le serveur et les MCP sont vérifiés.

---

## Vérifier l'état

    ./opencode-project status /home/slavielle/workspace/mon-projet

Cette commande affiche :

- l'état du conteneur ;
- l'état du serveur OpenCode ;
- l'état des connexions MCP.

Pour connaître précisément l'état des MCP :

    docker compose exec opencode opencode mcp list

---

# Diagnostic

La commande `diagnose` permet de vérifier rapidement l'état d'OpenCode, du conteneur et de l'authentification MCP GitLab, sans modifier la configuration.

    ./opencode-project diagnose /home/slavielle/workspace/refonte-stgs

Elle vérifie notamment :

- que le conteneur OpenCode fonctionne ;
- que le serveur OpenCode répond ;
- que le répertoire `HOME` est correctement configuré ;
- que les données d'authentification GitLab sont présentes ;
- que MCP GitLab est authentifié et connecté.

Pour vérifier également Thunderbird MCP :

    docker compose exec opencode opencode mcp list

Résultat attendu :

    ┌  MCP Servers

    │
    ●  ✓ gitlab connected (OAuth)
    │      https://gitlab.makina-corpus.net/api/v4/mcp
    │
    ●  ✓ thunderbird connected
    │      /opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64
    │
    └  2 server(s)

Cette commande est recommandée en premier en cas de problème avec les MCP.

---

# Réinitialisation de l'authentification GitLab

La commande `reset-auth` permet de réinitialiser proprement l'authentification OAuth de GitLab lorsque celle-ci est devenue invalide.

    ./opencode-project reset-auth /home/slavielle/workspace/refonte-stgs

La commande supprime les informations OAuth actuellement stockées dans :

    opencode-home/.local/share/opencode/mcp-auth.json

**Attention : ce fichier contient des informations sensibles et ne doit jamais être commitée dans Git.**

Après la réinitialisation, OpenCode demande une nouvelle authentification OAuth GitLab. Une fois celle-ci terminée, la connexion MCP est vérifiée automatiquement.

En cas de problème avec MCP GitLab, l'ordre recommandé est donc :

    ./opencode-project diagnose /home/slavielle/workspace/refonte-stgs

puis, si nécessaire :

    ./opencode-project reset-auth /home/slavielle/workspace/refonte-stgs

---

# Aide

Le script accepte les commandes suivantes :

    start
    stop
    restart
    status
    diagnose
    reset-auth

Exemple :

    ./opencode-project start /home/slavielle/workspace/refonte-stgs

> **Note :** le script actuel n'implémente pas de commande `help` dédiée. En cas de commande inconnue ou d'absence de commande, il affiche automatiquement l'aide.

---

# MCP GitLab

Le serveur OpenCode utilise le MCP GitLab distant :

    https://gitlab.makina-corpus.net/api/v4/mcp

La configuration se trouve dans :

    opencode-home/.config/opencode/opencode.jsonc

Exemple :

    {
      "$schema": "https://opencode.ai/config.json",
      "mcp": {
        "gitlab": {
          "type": "remote",
          "url": "https://gitlab.makina-corpus.net/api/v4/mcp",
          "oauth": {
            "callback_port": 19876
          }
        }
      }
    }

L'authentification OAuth est persistée dans `opencode-home`.

Une authentification manuelle peut être déclenchée avec :

    docker compose exec opencode opencode mcp auth gitlab

Vérifier l'authentification :

    docker compose exec opencode opencode mcp auth list

Vérifier la connexion MCP :

    docker compose exec opencode opencode mcp list

Résultat attendu :

    ● ✓ gitlab connected (OAuth)
        https://gitlab.makina-corpus.net/api/v4/mcp

Après une nouvelle authentification OAuth, le conteneur est redémarré afin qu'OpenCode recharge les outils MCP.

---

# MCP Thunderbird

Le Thunderbird MCP permet à OpenCode d'accéder à Thunderbird via un serveur MCP local.

L'architecture est :

    OpenCode
       │
       │ stdio
       ▼
    thunderbird-mcp-linux-x86_64
       │
       │ HTTP :45678
       ▼
    Extension Thunderbird "MCP Server"
       │
       ▼
    Thunderbird

Le binaire Thunderbird MCP est installé sur l'hôte :

    ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64

Il est monté dans le conteneur sous :

    /opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64

Le fichier d'authentification Thunderbird MCP est situé sur l'hôte :

    ~/.thunderbird-mcp-auth

Il est monté dans le conteneur sous :

    /tmp/opencode-home/.thunderbird-mcp-auth

**Attention :** le fichier `~/.thunderbird-mcp-auth` est situé à côté du projet Docker, et non dans `~/opencode-docker/opencode-home/`.

Le répertoire `opencode-home` contient la configuration persistante d'OpenCode ; il ne contient pas le secret Thunderbird MCP.

---

## Installation Thunderbird

L'extension **MCP Server** doit être installée et active dans Thunderbird.

Le binaire doit être disponible sur l'hôte :

    ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64

Vérifier :

    ls -l ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64

Le fichier doit être exécutable.

Le fichier d'authentification doit également exister :

    ls -l ~/.thunderbird-mcp-auth

Ne jamais afficher son contenu.

---

## Configuration OpenCode

Le serveur Thunderbird est déclaré comme MCP local dans :

    opencode-home/.config/opencode/opencode.jsonc

Exemple :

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

Le binaire est disponible dans le conteneur grâce au montage :

    - ${HOME}/thunderbird-mcp:/opt/thunderbird-mcp:ro

Le fichier d'authentification est disponible grâce au montage :

    - ${HOME}/.thunderbird-mcp-auth:/tmp/opencode-home/.thunderbird-mcp-auth:ro

Comme le conteneur utilise :

    HOME=/tmp/opencode-home

le Thunderbird MCP retrouve automatiquement le fichier :

    /tmp/opencode-home/.thunderbird-mcp-auth

---

## Vérifier Thunderbird MCP

Commande :

    docker compose exec opencode opencode mcp list

Résultat attendu :

    ● ✓ thunderbird connected
        /opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64

Si le MCP Thunderbird est `connected`, OpenCode peut utiliser ses outils.

---

# OpenCode Desktop

Le serveur Docker est accessible depuis OpenCode Desktop avec :

    http://127.0.0.1:4096

Les projets peuvent être ajoutés sous le serveur OpenCode Docker.

Important : le fait qu'un projet apparaisse dans OpenCode Desktop ne signifie pas qu'il est actuellement monté dans le conteneur.

Le projet réellement accessible par le serveur Docker est celui défini par :

    OPENCODE_PROJECT

Lorsqu'un autre projet est démarré avec `opencode-project`, il est recommandé de sélectionner ce même projet dans OpenCode Desktop.

---

# Isolation

Le conteneur ne monte que le projet courant :

    Hôte

    /home/slavielle/workspace/mon-projet
                 │
                 │ bind mount
                 ▼
    Conteneur

    /home/slavielle/workspace/mon-projet

Les autres projets présents sur l'hôte ne sont pas montés dans le conteneur.

Par exemple, lorsque :

    /home/slavielle/workspace/drupal-test-nuclia

est le projet courant, le conteneur peut accéder à ce projet mais ne dispose pas automatiquement de :

    /home/slavielle/workspace/refonte-stgs

s'il n'est pas monté.

Le conteneur :

- tourne avec l'utilisateur `1000:1000` ;
- ne monte pas le `$HOME` complet ;
- ne monte qu'un projet ;
- utilise un répertoire `HOME` persistant dédié à OpenCode ;
- utilise `no-new-privileges` ;
- expose le serveur OpenCode sur le port `4096` ;
- monte le binaire Thunderbird MCP en lecture seule ;
- monte le fichier d'authentification Thunderbird en lecture seule.

---

# Vérifications

## Serveur

    curl -s http://127.0.0.1:4096/global/health

Réponse attendue :

    {"healthy":true,"version":"1.18.18"}

---

## Utilisateur du conteneur

    docker compose exec opencode id

Résultat attendu :

    uid=1000 gid=1000 groups=1000

---

## Répertoire courant

    docker compose exec opencode pwd

Le résultat doit correspondre au projet défini par :

    OPENCODE_PROJECT

---

## État du conteneur

    docker compose ps

---

## MCP

    docker compose exec opencode opencode mcp list

Résultat attendu :

    ● ✓ gitlab connected (OAuth)
        https://gitlab.makina-corpus.net/api/v4/mcp

    ● ✓ thunderbird connected
        /opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64

---

## Binaire Thunderbird MCP

    docker compose exec -T opencode \
      sh -c 'ls -l /opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64'

---

## Authentification Thunderbird MCP

Vérifier uniquement l'existence du fichier :

    docker compose exec -T opencode \
      sh -c 'ls -l /tmp/opencode-home/.thunderbird-mcp-auth'

Ne pas utiliser `cat` ou une commande équivalente sur ce fichier.

---

# Commandes Docker utiles

Démarrer :

    docker compose up -d

Arrêter :

    docker compose stop

Arrêter et supprimer le conteneur :

    docker compose down

Reconstruire l'image :

    docker compose build opencode

Reconstruire puis démarrer :

    docker compose up -d --build

État :

    docker compose ps

Logs :

    docker compose logs -f opencode

Healthcheck :

    curl -s http://127.0.0.1:4096/global/health

Dans l'utilisation courante, il est préférable d'utiliser `opencode-project` plutôt que de modifier manuellement `.env`.

---

# Workflow normal

Le workflow recommandé est :

    1. Choisir le projet
            │
            ▼
    2. ./opencode-project start /home/slavielle/workspace/mon-projet
            │
            ▼
    3. Le projet est configuré dans .env
            │
            ▼
    4. Le conteneur est démarré si nécessaire
            │
            ▼
    5. OpenCode Server démarre
            │
            ▼
    6. Le MCP GitLab est vérifié
            │
            ▼
    7. Les MCP sont disponibles
       ├── GitLab
       └── Thunderbird
            │
            ▼
    8. OpenCode Desktop se connecte à
       http://127.0.0.1:4096

Pour arrêter :

    ./opencode-project stop /home/slavielle/workspace/mon-projet

Pour redémarrer :

    ./opencode-project restart /home/slavielle/workspace/mon-projet

Pour vérifier :

    ./opencode-project status /home/slavielle/workspace/mon-projet

Un seul projet est monté dans le conteneur à un instant donné.

---

# Principe de sécurité

L'objectif n'est pas de fournir une sandbox de sécurité absolue, mais une isolation simple et robuste pour un usage local.

La protection principale repose sur le montage Docker :

    Projet courant
         │
         ▼
    Docker bind mount
         │
         ▼
    OpenCode

OpenCode ne reçoit pas un accès général au répertoire personnel de l'utilisateur.

Les protections complémentaires sont :

- exécution avec l'utilisateur hôte (`UID:GID`) ;
- montage limité au projet courant ;
- `no-new-privileges` ;
- configuration OpenCode dans un répertoire dédié ;
- serveur accessible localement ;
- binaire Thunderbird MCP monté en lecture seule ;
- fichier d'authentification Thunderbird monté en lecture seule.

Le fichier :

    ~/.thunderbird-mcp-auth

est toutefois un secret d'authentification et doit rester strictement privé.

---

# Git

Les fichiers de configuration utiles sont versionnés, tandis que les données locales et runtime ne doivent pas l'être.

À versionner notamment :

    compose.yaml
    Dockerfile
    README.md
    .gitignore
    opencode-project
    opencode-home/.config/opencode/opencode.jsonc

À ne pas versionner :

    .env
    opencode-home/.cache/
    opencode-home/.local/
    opencode-home/.npm/
    .idea/

Le fichier :

    ~/.thunderbird-mcp-auth

est situé **en dehors du dépôt** et ne doit jamais être copié dans `opencode-home` ni ajouté au dépôt Git.

Le répertoire local contenant le binaire Thunderbird MCP :

    ~/thunderbird-mcp/

est également situé en dehors du dépôt.

---

# Version actuelle

OpenCode Server :

    1.18.18

Base de l'image Docker :

    Debian Bookworm Slim

Image Docker :

    Image locale construite depuis Dockerfile

Thunderbird :

    140.7.1 ESR

Thunderbird MCP :

    0.1.1

Serveur OpenCode :

    127.0.0.1:4096

Extension Thunderbird MCP :

    127.0.0.1:45678

MCP configurés :

    GitLab
    Thunderbird
