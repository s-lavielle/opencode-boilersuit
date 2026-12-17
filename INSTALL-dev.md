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

Le binaire OpenCode du conteneur vient de l'image **artefact**
`opencode-patched:<version>` (`Dockerfile.opencode`) : sources d'OpenCode
(tag `v<version>`), patch de l'UI web appliqué
(`patches/opencode-web-plugin-bridge.patch`), build Bun.

```bash
docker build -f Dockerfile.opencode --build-arg OPENCODE_VERSION=2.3.2 \
  -t opencode-patched:2.3.2 .
```

Pour monter de version :

1. incrémenter `ARG OPENCODE_VERSION` dans `Dockerfile` et le tag de
   l'artefact ensemble ;
2. revalider le patch sur le nouveau tag (`git apply --check`) ;
3. rebâtir l'artefact ci-dessus, puis
   `./boilersuit build <projet> && ./boilersuit restart <projet>`.

Le rebuild courant de l'image du projet ne rebâtit pas les sources
d'OpenCode : la couche artefact est mise en cache par Docker.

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
  (`runner/`) ;
- `project-runner/` — runner-app (serveur MCP `run`, socket Unix, proxy
  Node monté dans le conteneur OpenCode) ;
- `host-runner/` — runner-host (serveur MCP `host_list`/`host_run`,
  catalogue `host-commands.yaml`, alias de confiance `boilersuit.*`) ;
- `config/` — templates copiés dans chaque instance (`AGENTS.md`,
  `opencode.jsonc`) ;
- `plugins/` — plugins OpenCode installés dans chaque instance par
  `boilersuit sync` ;
- `compose.d/`, `config.d/hooks/post-sync` — coutures d'extension
  (absentes par défaut, voir README).

## Pour aller plus loin

La cartographie détaillée des paquets vit dans
`agent/knowledge/project/` (architecture d'exécution, outillage,
host-runner…).
