# Image Docker de l'instance : build et modules

> Première rédaction : 2026-11-24. Concerne `Dockerfile`, le build arg
> `MODULES` et les `modules/*/image/install.sh`.
> Mise à jour : 2026-11-25 — contexte de build (`.dockerignore`) et image
> par instance.

## En bref

L'image d'une instance (`Dockerfile`, base Debian Bookworm Slim) embarque
OpenCode Server et **les dépendances logicielles des modules actifs** :
MCP, binaires et outils s'y installent au **build** via
`modules/<auteur>/<bibliotheque>/image/install.sh`, jamais à la main sur l'hôte. Seuls des
**prérequis environnement** restent côté hôte : jetons et fichiers
d'identifiants, session X11, OpenCode Desktop, et Thunderbird pour le
module optionnel (binaire monté depuis l'hôte).

## En détail

### Sélection des modules au build

Le build arg `MODULES` du Dockerfile liste les modules dont les scripts
`image/install.sh` sont exécutés (en root, après la couche cœur) :

- `boilersuit build` ne passe que les **modules actifs** de l'instance
  (`tools/compose/client.py`, `build --build-arg MODULES=…`) ;
- lancé à la main (`docker compose build`), le défaut du Dockerfile est un
  **ensemble historique** (`gitlab mail-mini mail-imap playwright
  project-runner`) : il ne couvre pas tous les modules du catalogue
  (`github`, `gortex` en sont absents) ;
- un module sans `image/install.sh` est ignoré au build — `penpot` (MCP
  distant), `thunderbird` (binaire monté depuis l'hôte), `project-runner`
  et `host-runner` (fragments et règles seulement).

Après un changement d'activation d'un module à image : `build` puis
`restart`. La couche cœur (paquets système, OpenCode) n'est jamais
rebâtie quand seul `MODULES` change : le cache Docker reste efficace.

### Contexte de build (`.dockerignore`)

Le contexte de build est la **racine du dépôt** (`compose.yaml`,
`build.context: .` ; idem pour `build_outillage()` et
`Dockerfile.outillage`). Le Dockerfile d'instance ne copie pourtant que
`modules/`, et celui d'outillage ne copie rien.

Le `.dockerignore` racine est donc une **liste blanche** : n'entrent dans
le contexte que `modules/` et les `Dockerfile*`. Sans lui, chaque build
archive `opencode-home/` (données des instances : plusieurs Go, sockets
Unix et stores sqlite) et `tmp/` pour rien — les builds mettent des
minutes à expédier le contexte et échouent sur les sockets
(« archive/tar: sockets not supported ») et les sqlite en cours d'écriture
(2026-11-25, observé au `start` d'un nouveau projet). Si un Dockerfile
vient à copier autre chose, l'ajouter au `.dockerignore`.

### Une image par instance (build implicite au `start`)

Aucune clé `image:` dans `compose.yaml` : Compose nomme l'image
`<projet-compose>-opencode`, soit `opencode-<nom>-<hash6>-opencode`
(`tools/instance/identity.py`) — **une image par instance**. Conséquence :
le `start` d'un **nouveau** projet déclenche toujours un build complet
(`docker compose up -d` construit l'image absente), et `boilersuit build`
reste nécessaire après un changement de modules actifs — deux instances
aux jeux de modules différents ne partagent pas leur image.

Le build reste rapide quand rien ne change : les couches cœur (paquets
système, OpenCode) sont identiques d'une instance à l'autre et tombent en
**cache Docker** ; seule la couche `MODULES` varie avec les modules actifs.
Avant le `.dockerignore` (voir ci-dessus), ce cache n'aidait pas : le
contexte surdimensionné était archivé à chaque build avant toute recherche
de cache.

### Intégrité des dépendances installées

Chaque `install.sh` **épingle** sa dépendance (version + SHA256, ou commit
git) : toute mise à jour change ces valeurs et passe par un commit. Le
pattern est détaillé dans `modules-forge.md` (binaires) et
`modules-mail.md` (IMAP) ; le README « Modules — Image et Compose » fait
foi. Pour un sidecar, l'épinglage porte sur le **tag SHA de l'image**
(`compose.yaml`) — même discipline, jamais `latest`.

### Localisation des composants (source des confusions)

Une liste de composants doit dire **où** ils vivent (vérifié 2026-11-24,
voir `errata.md`) :

- **dans l'image** : OpenCode Server (paquet npm
  `@opencode/cli-linux-x64`), Node.js 20, les MCP des modules
  (`imap-mini-mcp`, `imap-draft-mcp`, `github-mcp-server`, `gortex`,
  playwright…) ;
- **dans un sidecar** (service Compose dédié, image épinglée
  indépendante) : la façade MCP de `skill-distiller` — image GHCR
  `ghcr.io/s-lavielle/skill-distiller`, tag SHA épinglé dans
  `modules/s-lavielle/skill-distiller/compose.yaml`, projet cible monté en `/work`,
  endpoint en boucle locale sur le port d'instance (2026-11-27). Rien à
  builder dans notre image pour ce module ;
- **sur l'hôte** : Docker + Compose, git/curl/iproute2, session X11,
  OpenCode Desktop, fichiers `~/.config/opencode/*.env` ; pour le seul
  module `mareurs/thunderbird-mcp`, le binaire `~/thunderbird-mcp/` et
  `~/.thunderbird-mcp-auth` (montés en lecture seule) ;
- **Python de l'hôte** (3.13+, venvs, `jsonschema`) : uniquement le
  **mode classique** ; le mode container s'en passe — voir
  `architecture-outillage.md`, « Deux modes d'exécution ».

Détail des installations : `INSTALL-dev.md` (dépendances épinglées) et
la documentation de chaque module (`modules/<auteur>/<bibliotheque>/README.md`).
