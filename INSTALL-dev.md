# Développement d'opencode-boilersuit — environnement et maintien

Document destiné aux **développeurs d'opencode-boilersuit** (pas aux
utilisateurs : voir [INSTALL.md](INSTALL.md)).

## Environnements sans Docker (sandbox d'agent)

La CLI `boilersuit` s'exécute dans l'image d'outillage : sans Docker,
aucune commande n'est disponible — y compris les plus légères. Seuls les
tests unitaires tournent sans Docker (voir « Tests »). Ne pas « simuler »
Docker : signaler la limite.

## Exécution de la CLI et des runners

Mode nominal unique : la CLI et les runners MCP s'exécutent dans l'image
d'outillage (`Dockerfile.outillage`), le checkout monté aux mêmes chemins
absolus qu'en local — les modifications du code sont visibles sans
reconstruire l'image ; seuls les changements de dépendances demandent
`./boilersuit outillage build`. Aucun Python sur l'hôte : ni pour la CLI,
ni pour les runners, ni pour les démons relais (`hostrelayd.sh` génère
son jeton en shell).

**Résidu de bootstrap** : l'image ne peut pas se construire depuis
elle-même — le lanceur exécute `outillage build` en `docker build`
direct quand elle est absente. C'est la seule chose qu'il fait hors de
l'image.

## Tests

Les tests sont en `unittest` (bibliothèque standard), sans Docker — un
Python 3 local suffit : c'est un besoin de développement, pas une
dépendance du produit (l'exécution nominale n'en demande aucun) :

```bash
python3 -m unittest discover -s tools/tests -t tools
```

Un lot est livré avec la suite verte ; un test de non-régression
accompagne chaque bug fix (il doit échouer sans le correctif).

## Version d'OpenCode Server

Le binaire OpenCode du conteneur vient des **releases officielles**
(GitHub `anomalyco/opencode`) : le Dockerfile télécharge l'archive
**glibc** `opencode-linux-<arch>.tar.gz` et vérifie son **empreinte
sha256** avant installation. Aucune compilation, aucun patch — l'outil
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
  bootstrap de l'image d'outillage, `exec` de la CLI Python dans l'image ;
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
  (absentes par défaut, voir plus bas).

## Coutures d'extension

L'outil est autonome, mais deux points d'accroche permettent à un
outillage externe de le compléter sans le modifier :

- **`compose.d/*.yaml`** — fragments Compose fusionnés au compose de
  base, **en plus** des fragments des modules actifs (sidecars,
  services additionnels). Les fragments sont triés, aucun par défaut :

  ```bash
  docker compose -f compose.yaml -f compose.d/<fragment>.yaml …
  ```

- **`config.d/hooks/post-sync`** — script exécuté par la
  resynchronisation (`start`/`restart`), jamais bloquant, avec
  l'identité de l'instance en environnement (`OPENCODE_PROJECT`,
  `OPENCODE_HOME`, `OPENCODE_PORT`, `OPENCODE_CONFIG_DIR`) : un
  outillage y branche sa génération de configuration.

Aucun des deux n'existe par défaut : leur absence ne change rien au
comportement de l'outil.

## Pour aller plus loin

La documentation d'OpenCode lui-même :
[opencode.ai/docs](https://opencode.ai/docs/) (configuration, MCP,
serveur, Docker).
