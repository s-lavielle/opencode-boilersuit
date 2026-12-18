# Architecture d'exécution : où s'exécutent les commandes

> Première rédaction : 2026-11-12. Concerne le montage des instances
> (`compose.yaml`), le module `boilersuit/project-runner` et l'usage de la CLI.
> Mise à jour : 2026-11-18 — emplacement et déplacement du checkout.
> Mise à jour : 2026-11-20 — commandes Compose hôte-seulement.
> Mise à jour : 2026-11-26 — détection du conteneur applicatif, mode dégradé.
> Mise à jour : 2026-11-26 — réintégration de `CONTEXT.md` : isolation
> par projet, exploitation du runner, navigateur dans le conteneur.
> Mise à jour : 2026-11-30 — en mode container, toute la CLI exige docker.

## En bref

Trois contextes d'exécution : le **conteneur OpenCode** (où vit
l'agent), le **conteneur `app`** (la stack du projet géré) et
l'**hôte** (CLI `boilersuit` et runner MCP) — qui, en **mode
container**, devient l'image d'outillage (même montage, mêmes chemins ;
voir `architecture-outillage.md`, « Deux modes d'exécution »). Les opérations
git sur les worktrees doivent voir les chemins hôte : elles
s'exécutent côté hôte, jamais depuis `app`.

## En détail

### Montage de l'instance

Le conteneur OpenCode ne monte que :

- `${OPENCODE_PROJECT}` — le projet, **au même chemin** que côté hôte
  (les chemins git restent valides des deux côtés) ;
- `${OPENCODE_HOME}:/tmp/opencode-home` — données et configuration de
  l'instance.

Le checkout d'opencode-boilersuit n'y est pas monté : la CLI
`boilersuit` n'est donc **pas accessible** depuis une session
de projet géré (elle y est remplacée par le MCP `boilersuit/project-runner` et par
`git` direct).

### Le checkout et son déplacement

Le checkout vit sur l'hôte, à un chemin libre (`~/opencode-boilersuit`
sur le poste de dev, ex-`~/opencode-docker`, renommé le 2026-11-18).
Dans une session qui travaille sur le dépôt lui-même, il apparaît comme
un **point de montage** : le renommer depuis la session est refusé
(EBUSY) — l'opération se lance depuis l'hôte, avec Docker.

Comportement d'un déplacement du checkout (constaté 2026-11-18) :

- `write_env` réécrit `.env.d/<id>.env` (chemins absolus, dont
  `OPENCODE_HOME`) **à chaque commande CLI**, pour le projet manipulé :
  après le déplacement, les chemins se régénèrent seuls — pas de `sync`
  particulier requis. Le fichier porte aussi des **clés dérivées du port
  d'instance** : `OPENCODE_PORT` (base), `SKILL_DISTILLER_MCP_PORT`
  (port + 20000, sidecar du module s-lavielle/skill-distiller, 2026-11-27) — sur le
  modèle de `service_port` (port + 10000). Une valeur ajoutée à la main
  dans ce fichier serait effacée à la réécriture : y passer par
  `write_env` uniquement ;
- les identifiants d'instance (nom, hash, port, nom Compose) dérivent du
  chemin du **projet géré** : un déplacement du checkout ne les change
  pas ;
- les bind mounts en cours (`${OPENCODE_HOME}`, `${OPENCODE_PROJECT}`)
  survivent au `mv` de leur source : conteneurs et sessions ouverts
  continuent de fonctionner pendant la transition ;
- après le `mv` : `git worktree repair` depuis le nouveau chemin (les
  fichiers `.git` des worktrees pointent en absolu sur l'ancien
  checkout), puis redémarrer les instances pour qu'elles montent le
  nouveau chemin ;
- piège : recréer un conteneur avec un `.env` périmé monterait un chemin
  inexistant — Docker crée alors un **volume vide** et l'instance paraît
  réinitialisée. La régénération par `write_env` protège, à condition de
  repasser par la CLI.

### Les runners MCP (project-runner et host-runner)

```text
agent (conteneur OpenCode) → proxy Node (conteneur) → socket Unix → runner Python (hôte ou image d'outillage)
```

Deux runners partagent cette tuyauterie (un socket par runner et par
instance, même relais `socket_server.py`) — tous deux au **socle de
modules** :

- `project-runner` : `run` exécute la commande dans le conteneur `app`
  (`docker exec`) — `requires_lock` / `token` y déclarent la dépendance
  au code modifié ; `webtest` (reserve / activate / restore / release /
  status / force) s'exécute **côté runner** (hôte en mode classique,
  conteneur d'outillage en mode container) : canal du verrou de test ;
- `host-runner` : `host_run` exécute des **alias de commandes hôtes
  pré-déclarés** (jamais de ligne de commande libre sur l'hôte) — voir
  `knowledge/project/host-runner.md`.

Le socket du runner est monté comme **fichier** dans le conteneur OpenCode
(`modules/boilersuit/project-runner/compose.yaml`) : un conteneur en marche garde
l'ancien inode quand le socket est recréé, et les proxies MCP perdent leur
backend. `restart` doit donc recycler les runners **puis** redémarrer
réellement le service (arrêt puis `up`, jamais `up` seul qui est
idempotent) : chaque démarrage remonte les bind mounts sur les sockets
neufs (constaté le 2026-11-26).

### Exploitation du runner (PID, logs, redémarrages)

Chaque runner est un processus de l'hôte, lancé et arrêté par la CLI :

- PID : `<home>/project-runner.pid` et `<home>/host-runner.pid` ;
  log : `<home>/project-runner.log` ;
- `start` : environnement → runner → socket → conteneur → attente du
  serveur → vérification des MCP ; `stop` inverse le sens et supprime
  PID et socket. `up` et `stop` couvrent **tous les services Compose**
  du projet (opencode + sidecars de modules, 2026-11-27) : un sidecar ne
  survit jamais au stop — il garderait son port d'instance ;
- **`restart` ne redémarre pas le runner** : le socket Unix est
  bind-mounté dans le conteneur — recréer le processus propriétaire du
  socket pendant que le conteneur existe risque de rompre le montage
  (inode) ;
- `socket_server.py` supprime le socket existant au démarrage
  (`unlink`) : acceptable parce que le runner démarre avant le conteneur
  et que `restart` ne le touche pas. Cas non traité — runner mort,
  conteneur vivant, socket à recréer : amélioration connue, non
  bloquante.

### Le conteneur applicatif (`app`) : mode nominal et mode dégradé

Le conteneur `app` (service de la stack du projet géré) est le **mode
nominal**. Son absence ne bloque jamais rien : le poste fonctionne alors
en **mode dégradé** — git, fichiers et verrou d'essai restent
utilisables, seules les exécutions dans `app` manquent.

**Service et utilisateur paramétrables** (2026-11-26) : `app` est une
convention, pas une contrainte. Un projet dont la stack nomme autrement
son service Compose (cas skill-distiller, service `skill-distiller`) ou
son utilisateur d'exécution le déclare dans ses settings — fragment
`app-container` (socle), section `app_container: {service, user}` — et
`write_env` propage les valeurs dans `.env.d/<id>.env` (clés
`APP_SERVICE` / `APP_USER`, défauts `app` / `app`). Le runner les lit
via `projects.project_env` (pas de YAML côté runner) : détection
(`appstate.service_name`), exécution (`appstate.exec_user`, `docker
exec -u`), webtest (`cache_clear`) et affichages suivent le service
déclaré.

L'état est détecté par `project-runner/src/appstate.py`, source unique
partagée par le runner (`run`, `webtest status`) et la CLI (`start`,
`status`, `diagnose` — import via `RUNNER_SRC_DIR`, même patron que
hostcheck) :

- états normalisés : `running` (EN MARCHE, avec l'id), `stopped`
  (ARRÊTÉ), `absent` (ABSENT : pas de stack Compose ou pas de service
  `app`), `unavailable` (DOCKER INDISPONIBLE : docker introuvable ou
  Compose en erreur) ;
- `run()` renvoie un message dégradé : état, ce qui reste possible, et
  `docker compose up -d app` à faire exécuter par **l'utilisateur** —
  l'agent ne modifie jamais les fichiers de la stack du projet ;
- `webtest status` affiche « Conteneur <service> : … » (lecture seule) ;
- `boilersuit start` signale l'absence et demande « Continuer quand
  même ? [O/n] » (défaut oui ; hors TTY, simple avertissement) ;
- `status` et `diagnose` affichent l'état ; `diagnose` compte l'absence
  en **avertissement**, pas en problème — le mode dégradé reste sain et
  n'est jamais pénalisé.

### Pourquoi une instance par projet (décision)

Le système repose volontairement sur un conteneur OpenCode + un runner
MCP + un socket Unix + un HOME + un env Compose **par projet**. Cette
isolation est à conserver :

- le tool `run` (et `host_run`) a toujours un contexte projet explicite —
  pas de service global à qui redemander « quel projet ? » ;
- pas de collisions entre instances : ports, sockets, bases, images ;
- un runner global partagé ne deviendrait pertinent que si le modèle
  actuel devenait insuffisant — ce n'est pas le cas (état 2026-11).

### Navigateur dans le conteneur (module `microsoft/playwright-mcp`)

Chromium tourne dans le conteneur OpenCode et affiche ses fenêtres sur le
bureau de l'hôte. Trois détails à connaître, documentés dans le module
(`modules/microsoft/playwright-mcp/`, source faisant foi) :

- **`--browser=chromium`** (config MCP) : Playwright MCP cherche Chrome
  par défaut (`/opt/google/chrome/chrome`) ; l'image embarque le
  Chromium distribué par Playwright — le navigateur est donc forcé ;
- **X11** : montages `${XAUTHORITY}` et `/tmp/.X11-unix`, `DISPLAY` et
  `XAUTHORITY` requis au démarrage (fragment Compose du module ; sous
  Wayland, XWayland fournit le socle) ;
- **seccomp** (`seccomp-playwright.json`, profil Moby + `clone`,
  `setns`, `unshare`) : le profil Docker par défaut bloque la création de
  user namespaces sans `CAP_SYS_ADMIN`, alors que Chromium s'en sert pour
  son sandbox Linux. Contrôle dans le conteneur : `unshare -Ur true`.

### Conséquences pour les agents

- **Les commandes Compose sont hôte-seulement** : `start`, `stop`,
  `restart`, `build`, `forget` appellent `docker compose` — depuis le
  conteneur OpenCode, ni la CLI docker ni le socket ne sont là : la
  commande échoue (« docker est introuvable » en mode container, code
  127 en mode host), **y compris depuis une session opencode-boilersuit**
  où le checkout est monté (constaté le 2026-11-20). Les opérations
  d'infrastructure d'instance se lancent depuis l'hôte.

- **En mode container, c'est toute la CLI qui exige docker** : le script
  `boilersuit` enveloppe chaque commande dans un `docker run` (image
  d'outillage) — un environnement sans docker refuse donc **toute**
  commande (code 127), `hostcheck` et `validate-settings` compris, même
  là où le checkout est monté (constaté le 2026-11-30 depuis une session
  opencode-boilersuit). Ces contrôles se lancent depuis l'hôte.

- **Worktrees depuis une session de projet géré** : par `git` direct
  (le projet est monté au même chemin, le `gitdir` reste valide) ; les
  commandes `worktree add|remove|close|prune` de la CLI sont réservées
  aux contextes où la CLI est exécutable (hôte, ou session disposant de
  docker et de l'image d'outillage).
- **Jamais depuis `app`** : un `git worktree add` exécuté dans le
  conteneur applicatif écrit un `gitdir` invalide côté hôte.
- La purge des lots livrés (voir le skill `worktrees-modele`) n'est
  déclenchée ni par `boilersuit/project-runner.webtest` ni depuis les sessions
  gérées.
