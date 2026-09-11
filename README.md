# OpenCode Desktop + Docker

Configuration locale permettant d'utiliser OpenCode Desktop comme interface graphique, avec le serveur OpenCode exécuté dans un conteneur Docker limité au projet courant.

## Configuration

- Ubuntu 22.04
- Docker 29.7.2
- Docker Compose 5.5.0
- OpenCode Desktop
- OpenCode Server 1.18.18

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
       └── projet courant uniquement
```

Le conteneur est recréé lorsqu'on change de projet.

## Fichiers

```text
~/opencode-docker/
├── compose.yaml
├── .env
└── opencode-project
```

### `.env`

Le projet courant est défini par `OPENCODE_PROJECT`.

Exemple :

```dotenv
UID=1000
GID=1000
OPENCODE_PROJECT=/home/slavielle/workspace/mon-projet
```

Le chemin du projet est modifié automatiquement par le script `opencode-project`.

### `compose.yaml`

```yaml
services:
  opencode:
    image: ghcr.io/anomalyco/opencode:1.18.18

    user: "${UID}:${GID}"

    environment:
      HOME: /tmp/opencode-home

    command: serve --hostname 0.0.0.0 --port 4096

    ports:
      - "127.0.0.1:4096:4096"

    volumes:
      - ${OPENCODE_PROJECT}:${OPENCODE_PROJECT}

    working_dir: ${OPENCODE_PROJECT}

    security_opt:
      - no-new-privileges:true
```

## Gestion des projets

Le script `opencode-project` permet de changer de projet.

### Sélectionner un projet

```bash
./opencode-project ~/workspace/mon-projet
```

Le script :

1. résout le chemin absolu du projet ;
2. vérifie que le répertoire existe ;
3. vérifie qu'il se trouve sous `~/workspace` ;
4. arrête le conteneur actuel ;
5. met à jour `OPENCODE_PROJECT` dans `.env` ;
6. recrée le conteneur ;
7. vérifie que le serveur OpenCode répond.

Exemple :

```bash
./opencode-project ~/workspace/drupal-test-nuclia
```

Résultat :

```text
Projet sélectionné : /home/slavielle/workspace/drupal-test-nuclia
Démarrage d'OpenCode...
Attente du serveur...

OpenCode est prêt.
Projet : /home/slavielle/workspace/drupal-test-nuclia
Serveur : http://127.0.0.1:4096
```

### Afficher le projet courant

```bash
./opencode-project
```

Exemple :

```text
Projet actuel :
OPENCODE_PROJECT=/home/slavielle/workspace/drupal-test-nuclia
```

## OpenCode Desktop

Le serveur Docker est accessible depuis OpenCode Desktop avec :

```text
http://127.0.0.1:4096
```

Les projets peuvent être ajoutés sous le serveur `OpenCode Docker`.

Important : le fait qu'un projet apparaisse dans OpenCode Desktop ne signifie pas qu'il est actuellement monté dans le conteneur.

Le projet réellement accessible par le serveur Docker est celui défini par `OPENCODE_PROJECT`.

Lorsqu'on change de projet avec `opencode-project`, il est recommandé de sélectionner ensuite ce même projet dans OpenCode Desktop.

## Isolation

Le conteneur ne monte que le projet courant :

```text
Hôte
/home/slavielle/workspace/mon-projet
             │
             ▼
Conteneur
/home/slavielle/workspace/mon-projet
```

Les autres projets présents sur l'hôte ne sont pas montés dans le conteneur.

Par exemple, lorsque `drupal-test-nuclia` était actif :

```text
/home/slavielle/workspace/drupal-test-nuclia
```

était accessible dans le conteneur, tandis que :

```text
/home/slavielle/workspace/refonte-stgs
```

n'existait pas dans le conteneur.

Cette isolation a été vérifiée directement avec Docker.

Le conteneur :

- tourne avec l'utilisateur `1000:1000` ;
- n'a pas accès au reste du `$HOME` ;
- ne voit pas les autres projets non montés ;
- expose OpenCode uniquement sur `127.0.0.1:4096` ;
- utilise `no-new-privileges`.

## Vérifications effectuées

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

Résultat :

```text
uid=1000 gid=1000 groups=1000
```

### Répertoire courant

```bash
docker compose exec opencode pwd
```

Le résultat correspond au projet défini par `OPENCODE_PROJECT`.

### Accès au projet

La lecture et l'écriture de fichiers dans le projet ont été testées avec succès.

## Commandes Docker utiles

Démarrer :

```bash
docker compose up -d
```

Arrêter :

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

## Changement de projet

Le workflow normal est :

```text
1. Choisir le projet
        │
        ▼
2. ./opencode-project ~/workspace/mon-projet
        │
        ▼
3. Le conteneur est recréé
        │
        ▼
4. OpenCode Server démarre avec ce projet
        │
        ▼
5. Sélectionner le même projet dans OpenCode Desktop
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

## Version actuelle

OpenCode Server :

```text
1.18.18
```

Image Docker :

```text
ghcr.io/anomalyco/opencode:1.18.18
```
