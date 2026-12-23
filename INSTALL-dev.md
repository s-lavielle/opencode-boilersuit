# Développement d'opencode-boilersuit — environnement et maintien

Document destiné aux **développeurs du socle** (pas aux utilisateurs :
voir [INSTALL.md](INSTALL.md)).

## Environnements sans Docker (sandbox d'agent)

Les commandes de cycle de vie ont besoin de Docker ; dans une sandbox
sans Docker, seules les commandes hors conteneur fonctionnent
(`alias`, `runtime`, `list`…). Les tests unitaires, eux, tournent sans
Docker. Ne pas « simuler » Docker : signaler la limite.

## Mode `host` (développement)

Le mode `host` exécute la CLI et les runners MCP en Python sur l'hôte —
c'est le mode de développement (interactions plus rapides, débogage).
Bascule : `./boilersuit runtime host` (`runtime container` pour revenir
au nominal). Le code exécuté est strictement le même dans les deux modes
(le checkout est monté aux mêmes chemins absolus dans l'image).

Prérequis Python :

| Outil | Rôle | Installation (Ubuntu) | Vérification |
|---|---|---|---|
| Python 3.13+ et `venv` | runners MCP | `sudo add-apt-repository ppa:deadsnakes/ppa && sudo apt install python3.13 python3.13-venv` | `python3.13 --version` |

Venvs, une fois **par checkout** (y compris les worktrees de test) :

```bash
python3.13 -m venv project-runner/.venv
project-runner/.venv/bin/pip install -e ./project-runner

python3.13 -m venv host-runner/.venv
host-runner/.venv/bin/pip install -e ./host-runner
```

Vérification :

```bash
project-runner/.venv/bin/python -c 'import mcp; print("runner OK")'
host-runner/.venv/bin/python -c 'import mcp; print("host-runner OK")'
```

Ces chemins sont préférés par la commande `boilersuit` et par
`socket_server.py`, avec repli sur le `python3` courant si le venv est
absent. Sans son venv, la commande `start` échoue au démarrage du runner
concerné.

**Résidu du mode nominal** : la commande `runtime` s'exécute toujours
sur l'hôte avec un `python3` minimal (bibliothèque standard seule) —
elle doit pouvoir désactiver le mode container quand il est cassé, elle
ne peut donc pas dépendre de l'image.

## Tests

Les tests sont en `unittest` (bibliothèque standard), sans Docker :

```bash
python3 -m unittest discover -s tools/tests -t tools
```

Un lot est livré avec la suite verte ; un test de non-régression
accompagne chaque bug fix (il doit échouer sans le correctif).

## Version d'OpenCode Server

Le binaire OpenCode du conteneur vient des **releases officielles**
(GitHub `anomalyco/opencode`) : le Dockerfile télécharge l'archive
**glibc** `opencode-linux-<arch>.tar.gz` et vérifie son **empreinte
sha256** avant installation. Aucune compilation, aucun patch — le socle
consomme OpenCode tel quel, sur une base Debian (habitat des scripts
`image/install.sh` des modules).

Pour monter de version :

1. incrémenter `ARG OPENCODE_VERSION` (tag de release, sans le `v`) **et**
   `ARG OPENCODE_SHA256` (empreinte de l'archive, visible dans les
   assets de la release) — ensemble, jamais l'un sans l'autre ;
2. changer `ARG OPENCODE_ARCH` si besoin (`x64` par défaut, `arm64`,
   `x64-baseline` pour les CPU sans AVX2) et son empreinte avec ;
3. `./boilersuit restart <projet>`.

`boilersuit start` et `restart` vérifient et construisent l'image à
chaque exécution : la version épinglée — et les modules actifs — sont
toujours ce qui tourne, y compris sur une machine déjà installée. Le
`build` explicite reste disponible pour inspecter la construction sans
toucher au conteneur.

La seule contrainte fonctionnelle est l'accord avec le client OpenCode
Desktop (un décalage affiche un avertissement de version à la
connexion).

## Image d'outillage

`Dockerfile.outillage` porte uniquement l'environnement d'exécution
(Python 3.13, docker-cli + Compose, git/ssh, `mcp[cli]`) : le code reste
monté depuis le checkout. La reconstruire après tout changement de
dépendance : `./boilersuit outillage build`. La contrainte `mcp[cli]`
doit rester en phase avec `project-runner/pyproject.toml` (test
dédié).

## Structure du code

- `boilersuit` — lanceur bash : relais hôtes (urlrelay, hostrelay),
  choix du mode d'exécution, `exec` de la CLI Python ;
- `tools/` — la CLI `boilersuit` (`cli/`), noyau commun (`common/`),
  frontière Docker unique (`compose/`), instances (`instance/`), runners
  (`runner/`), moteur de modules (`assets/`, `module_config/`, `deps/`) ;
- `modules/` — catalogue des modules (`auteur/bibliotheque`) : MCP,
  fragments Compose, installations image, règles ;
- `project-runner/` — runner-app (serveur MCP `run`, socket Unix, proxy
  Node monté dans le conteneur OpenCode) ;
- `host-runner/` — runner-host (serveur MCP `host_list`/`host_run`,
  catalogue `host-commands.yaml`, alias de confiance `boilersuit.*`) ;
- `config/` — templates copiés dans chaque instance (`AGENTS.md`,
  `opencode.jsonc`) ;
- `compose.d/`, `config.d/hooks/post-sync` — coutures d'extension
  (absentes par défaut, voir README).

## Pour aller plus loin

La documentation d'OpenCode lui-même :
[opencode.ai/docs](https://opencode.ai/docs/) (configuration, MCP,
serveur, Docker).
