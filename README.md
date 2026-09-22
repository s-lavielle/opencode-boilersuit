# OpenCode Desktop + Docker

Configuration locale permettant d'utiliser **OpenCode Desktop** comme interface graphique, avec le serveur OpenCode exécuté dans un conteneur Docker limité au projet courant.

Le projet courant est passé explicitement au script `opencode-project`. Un seul projet est monté dans le conteneur à la fois.

## Configuration

* Ubuntu 22.04
* Docker 29.7.2
* Docker Compose 5.5.0
* OpenCode Desktop
* OpenCode Server 1.18.18

## Architecture

```text
OpenCode Desktop
       │
       │ http://127.0.0.1:4096
       ▼
OpenCode Server
       │
       ▼
Docker container
       │
       ├── projet courant uniquement
       │
       └── configuration OpenCode persistante
```

Le serveur OpenCode écoute sur le port `4096`.

Le conteneur utilise le réseau de l'hôte (`network_mode: host`) afin de permettre notamment le fonctionnement de l'authentification OAuth du MCP GitLab.

## Fichiers

```text
~/opencode-docker/
├── compose.yaml
├── .env
├── .gitignore
├── README.md
├── opencode-project
└── opencode-home/
    └── .config/
        └── opencode/
            └── opencode.jsonc
```

### `.env`

Le projet courant est défini par `OPENCODE_PROJECT`.

Exemple :

```dotenv
UID=1000
GID=1000
OPENCODE_PROJECT=/home/slavielle/workspace/mon-projet
```

Le fichier `.env` est généré automatiquement par `opencode-project`.

Il ne doit pas être versionné dans Git.

## `compose.yaml`

Configuration actuelle :

```yaml
services:
  opencode:
    image: ghcr.io/anomalyco/opencode:1.18.18

    user: "${UID}:${GID}"

    environment:
      HOME: /tmp/opencode-home

    command: serve --hostname 0.0.0.0 --port 4096

    network_mode: host

    volumes:
      - ${OPENCODE_PROJECT}:${OPENCODE_PROJECT}
      - ./opencode-home:/tmp/opencode-home

    working_dir: ${OPENCODE_PROJECT}

    security_opt:
      - no-new-privileges:true
```

Le projet courant est monté à son emplacement d'origine dans le conteneur.

Le répertoire `opencode-home` est également monté afin de conserver la configuration et les données persistantes d'OpenCode entre les redémarrages du conteneur.

## Gestion du projet et du conteneur

Le script `opencode-project` permet de gérer OpenCode pour un projet donné.

Le chemin du projet est **obligatoire**.

### Démarrer OpenCode

```bash
./opencode-project start /home/slavielle/workspace/mon-projet
```

Le script :

1. vérifie que le projet existe ;
2. met à jour `.env` avec le chemin fourni ;
3. démarre le conteneur s'il n'est pas déjà démarré ;
4. attend que le serveur OpenCode réponde ;
5. vérifie la connexion au MCP GitLab ;
6. déclenche l'authentification OAuth si nécessaire ;
7. recharge OpenCode après authentification si nécessaire.

Exemple :

```bash
./opencode-project start /home/slavielle/workspace/refonte-stgs
```

Résultat :

```text
[INFO] Projet : /home/slavielle/workspace/refonte-stgs
[OK] Le container est déjà démarré.
[INFO] Attente du serveur OpenCode...
[OK] Serveur OpenCode disponible sur le port 4096.
[INFO] Vérification du MCP GitLab...
[OK] MCP GitLab connecté.

[OK] OpenCode est prêt.

  Projet  : /home/slavielle/workspace/refonte-stgs
  Serveur : http://127.0.0.1:4096
```

### Arrêter OpenCode

```bash
./opencode-project stop /home/slavielle/workspace/mon-projet
```

Le conteneur est arrêté avec :

```bash
docker compose stop
```

Il n'est pas supprimé.

### Redémarrer OpenCode

```bash
./opencode-project restart /home/slavielle/workspace/mon-projet
```

Le conteneur est redémarré puis le serveur et le MCP GitLab sont vérifiés.

### Vérifier l'état

```bash
./opencode-project status /home/slavielle/workspace/mon-projet
```

Cette commande affiche :

* l'état du conteneur ;
* l'état du serveur OpenCode ;
* l'état des connexions MCP.

## Diagnostic

La commande `diagnose` permet de vérifier rapidement l'état d'OpenCode, du conteneur et de l'authentification MCP GitLab, sans modifier la configuration.

```bash
./opencode-project diagnose /home/slavielle/workspace/refonte-stgs
```

Elle vérifie notamment :

* que le conteneur OpenCode fonctionne ;
* que le serveur OpenCode répond ;
* que le répertoire `HOME` est correctement configuré ;
* que les données d'authentification MCP sont présentes ;
* que MCP GitLab est authentifié et connecté.

Cette commande est recommandée en premier en cas de problème avec MCP GitLab.

## Réinitialisation de l'authentification GitLab

La commande `reset-auth` permet de réinitialiser proprement l'authentification OAuth de GitLab lorsque celle-ci est devenue invalide.

```bash
./opencode-project reset-auth /home/slavielle/workspace/refonte-stgs
```

Avant de supprimer les données d'authentification actuelles, la commande crée une sauvegarde locale dans :

```text
.mcp-auth.json
```

Cette sauvegarde contient des informations sensibles et **ne doit jamais être commitée dans Git**.

Après la réinitialisation, OpenCode demande une nouvelle authentification OAuth GitLab. Une fois celle-ci terminée, la connexion MCP est vérifiée automatiquement.

En cas de problème avec MCP GitLab, l'ordre recommandé est donc :

```bash
./opencode-project diagnose /home/slavielle/workspace/refonte-stgs
```

puis, si nécessaire :

```bash
./opencode-project reset-auth /home/slavielle/workspace/refonte-stgs
```


### Aide

```bash
./opencode-project help
```

## MCP GitLab

Le serveur OpenCode utilise le MCP GitLab distant :

```text
https://gitlab.makina-corpus.net/api/v4/mcp
```

La configuration se trouve dans :

```text
opencode-home/.config/opencode/opencode.jsonc
```

Exemple :

```json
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
```

L'authentification OAuth est persistée dans `opencode-home`.

Une authentification manuelle peut être déclenchée avec :

```bash
docker compose exec opencode opencode mcp auth gitlab
```

Vérifier l'authentification :

```bash
docker compose exec opencode opencode mcp auth list
```

Vérifier la connexion MCP :

```bash
docker compose exec opencode opencode mcp list
```

Résultat attendu :

```text
● ✓ gitlab connected (OAuth)
    https://gitlab.makina-corpus.net/api/v4/mcp
```

Après une nouvelle authentification OAuth, le conteneur est redémarré afin qu'OpenCode recharge les outils MCP.

## OpenCode Desktop

Le serveur Docker est accessible depuis OpenCode Desktop avec :

```text
http://127.0.0.1:4096
```

Les projets peuvent être ajoutés sous le serveur OpenCode Docker.

Important : le fait qu'un projet apparaisse dans OpenCode Desktop ne signifie pas qu'il est actuellement monté dans le conteneur.

Le projet réellement accessible par le serveur Docker est celui défini par :

```text
OPENCODE_PROJECT
```

Lorsqu'un autre projet est démarré avec `opencode-project`, il est recommandé de sélectionner ce même projet dans OpenCode Desktop.

## Isolation

Le conteneur ne monte que le projet courant :

```text
Hôte

/home/slavielle/workspace/mon-projet
             │
             │ bind mount
             ▼
Conteneur

/home/slavielle/workspace/mon-projet
```

Les autres projets présents sur l'hôte ne sont pas montés dans le conteneur.

Par exemple, lorsque :

```text
/home/slavielle/workspace/drupal-test-nuclia
```

est le projet courant, le conteneur peut accéder à ce projet mais ne dispose pas automatiquement de :

```text
/home/slavielle/workspace/refonte-stgs
```

s'il n'est pas monté.

Le conteneur :

* tourne avec l'utilisateur `1000:1000` ;
* ne monte pas le `$HOME` complet ;
* ne monte qu'un projet ;
* utilise un répertoire `HOME` persistant dédié à OpenCode ;
* utilise `no-new-privileges` ;
* expose le serveur OpenCode sur le port `4096`.

## Vérifications

### Serveur

```bash
curl -s http://127.0.0.1:4096/global/health
```

Réponse attendue :

```json
{"healthy":true,"version":"1.18.18"}
```

### Utilisateur du conteneur

```bash
docker compose exec opencode id
```

Résultat attendu :

```text
uid=1000 gid=1000 groups=1000
```

### Répertoire courant

```bash
docker compose exec opencode pwd
```

Le résultat doit correspondre au projet défini par :

```text
OPENCODE_PROJECT
```

### État du conteneur

```bash
docker compose ps
```

### MCP

```bash
docker compose exec opencode opencode mcp list
```

## Commandes Docker utiles

Démarrer directement :

```bash
docker compose up -d
```

Arrêter :

```bash
docker compose stop
```

Arrêter et supprimer le conteneur :

```bash
docker compose down
```

État :

```bash
docker compose ps
```

Logs :

```bash
docker compose logs -f opencode
```

Healthcheck :

```bash
curl -s http://127.0.0.1:4096/global/health
```

Dans l'utilisation courante, il est préférable d'utiliser `opencode-project` plutôt que de modifier manuellement `.env`.

## Workflow normal

Le workflow recommandé est :

```text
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
7. OpenCode Desktop se connecte à
   http://127.0.0.1:4096
```

Pour arrêter :

```text
./opencode-project stop /home/slavielle/workspace/mon-projet
```

Pour redémarrer :

```text
./opencode-project restart /home/slavielle/workspace/mon-projet
```

Pour vérifier :

```text
./opencode-project status /home/slavielle/workspace/mon-projet
```

Un seul projet est monté dans le conteneur à un instant donné.

## Principe de sécurité

L'objectif n'est pas de fournir une sandbox de sécurité absolue, mais une isolation simple et robuste pour un usage local.

La protection principale repose sur le montage Docker :

```text
Projet courant
     │
     ▼
Docker bind mount
     │
     ▼
OpenCode
```

OpenCode ne reçoit pas un accès général au répertoire personnel de l'utilisateur.

Les protections complémentaires sont :

* exécution avec l'utilisateur hôte (`UID:GID`) ;
* montage limité au projet courant ;
* `no-new-privileges` ;
* configuration OpenCode dans un répertoire dédié ;
* serveur accessible localement.

## Git

Les fichiers de configuration utiles sont versionnés, tandis que les données locales et runtime ne doivent pas l'être.

À versionner notamment :

```text
compose.yaml
README.md
.gitignore
opencode-project
opencode-home/.config/opencode/opencode.jsonc
```

À ne pas versionner :

```text
.env
opencode-home/.cache/
opencode-home/.local/
opencode-home/.npm/
.idea/
```

Le fichier `.env` contient notamment le chemin local du projet et est donc spécifique à la machine.

## Version actuelle

OpenCode Server :

```text
1.18.18
```

Image Docker :

```text
ghcr.io/anomalyco/opencode:1.18.18
```
