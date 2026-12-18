# Développement d'opencode-boilersuit — environnement et maintien

> Ce document concerne le **développement de l'outil lui-même** et le
> maintien de ses dépendances. Le déploiement nominal (utilisation) :
> [INSTALL.md](INSTALL.md). Référence technique : [README](README.md).

- Le parcours nominal ne demande **aucun Python sur l'hôte** ; les
  rares cas où il en faut sont décrits ici : environnements sans Docker
  (sandbox d'agent) et ancien mode `host` (historique).
- Les dépendances des modules sont **épinglées** dans leurs scripts
  d'installation : les faire évoluer est une décision explicite, tracée
  dans Git.

### Environnements sans Docker (sandbox d'agent)

Le lanceur `boilersuit` bloque toute commande en mode `container` si
Docker est absent (« docker est introuvable », code 127) — c'est
voulu : seule `runtime` reste exécutée sur l'hôte, pour désactiver le
mode précisément quand il est cassé. Dans un environnement sans Docker
(sandbox d'agent, développement), invoquer la CLI directement :

```bash
python3 tools/cli/__main__.py <commande>
```

Elle s'exécute sur l'hôte sans ré-exécution docker — les dépendances du
mode `host` ci-dessous sont alors requises (ex. `jsonschema` pour
`validate-context`).

### Ancien mode `host` (historique, à éviter)

L'ancien mode `host` exécute la CLI et les runners MCP en Python sur
l'hôte. Il ne dispense de rien — le conteneur applicatif reste requis,
donc Docker aussi — et **aucun cas d'installation nominale ne justifie
Python sur l'hôte** : il ne subsiste que pour le développement de
l'outil. Bascule : `./boilersuit runtime host` (`runtime container`
pour revenir au nominal).

Prérequis Python :

| Outil | Rôle | Installation (Ubuntu) | Vérification |
|---|---|---|---|
| Python 3.13+ et `venv` | runners MCP | `sudo add-apt-repository ppa:deadsnakes/ppa && sudo apt install python3.13 python3.13-venv` | `python3.13 --version` |
| `jsonschema` (Python) | validation des settings du projet (`validate-context`) | `python3 -m pip install --user 'jsonschema[format]'` | `python3 -c "import jsonschema"` |

Venvs, une fois **par checkout** (y compris les worktrees de test) :

```bash
python3.13 -m venv project-runner/.venv
project-runner/.venv/bin/pip install -e ./project-runner

# module boilersuit/host-runner activé seulement :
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

### Dépendances épinglées des modules

Chaque `modules/<auteur>/<bibliotheque>/image/install.sh` épingle sa dépendance (version +
SHA256, ou commit git) : toute mise à jour change ces valeurs, rebâtit
l'image (`./boilersuit build <projet>`) et passe par un commit.

| Module | Épinglage | Contenu installé dans l'image |
|---|---|---|
| `florianbuetow/imap-mini-mcp` | `COMMIT` (git) | `imap-mini-mcp`, compilé (`npm ci`, `npm run build`) dans `/opt/mailmini` |
| `zedong-peng/imap-draft-mcp` | `VERSION` + `SHA256` | `imap-draft-mcp`, binaire statique |
| `github/github-mcp-server` | `VERSION` + `SHA256` | `github-mcp-server` (empreinte = fichier checksums de la release) |
| `zzet/gortex` | `GORTEX_VERSION` (+ checksums de la release) | graphe de code du dépôt |
| `penpot/penpot`, `mareurs/thunderbird-mcp`, `boilersuit/project-runner`, `boilersuit/host-runner` | — | rien : MCP distant, binaire monté depuis l'hôte, fragments et règles |
| `s-lavielle/skill-distiller` | tag SHA de l'image GHCR dans `compose.yaml` | rien dans notre image : sidecar autonome (`ghcr.io/s-lavielle/skill-distiller`) |

Le build arg `MODULES` du Dockerfile n'exécute les scripts que des
modules **actifs** (`boilersuit build`) ; lancé à la main
(`docker compose build`), le défaut est un ensemble historique qui ne
couvre pas tous les modules. Détail : README « Modules — Image et
Compose », knowledge `image-docker.md`.

### Version d'OpenCode Server

Fixée par `OPENCODE_VERSION` dans le `Dockerfile` (actuellement
`2.3.2`) : l'incrémenter puis `build` + `restart` pour changer de
version.

Le binaire n'est plus téléchargé depuis npm : il est **bâti depuis les
sources** (monorepo Bun, tag `v<version>`) pour appliquer le patch
`patches/opencode-web-plugin-bridge.patch`, qui ouvre le chargement des
plugins GUI (volets, slots, pills) à l'UI web — voir knowledge
`plugin-gui.md`. Ce build est **découplé** : il vit dans l'image
artefact `opencode-patched` (`Dockerfile.opencode`), construite à part :

```bash
docker build -f Dockerfile.opencode --build-arg OPENCODE_VERSION=2.3.2 \
  -t opencode-patched:2.3.2 .
```

Construite **une fois** (et reconstruite seulement quand `OPENCODE_VERSION`
ou le patch changent, taguer alors la nouvelle version de l'artefact) :
le `Dockerfile` du projet se contente d'`FROM opencode-patched:<version>`
— les rebuilds courants de l'image d'une instance ne touchent plus aux
sources d'opencode. Les étapes de `Dockerfile.opencode` étant identiques
à l'ancien stage interne, le cache Docker du daemon rend la première
construction quasi immédiate sur un hôte qui a déjà bâti l'image.

À chaque montée de version, revalider le patch sur le nouveau tag dans un
checkout vierge
(`git apply --check patches/opencode-web-plugin-bridge.patch`) ; s'il ne
s'applique plus, le rebaser sur `packages/app/src/runtime/` (fichiers
`platform/web.ts` et `plugin/web-bridge.ts`).

### Tests

```bash
python3 -m unittest discover -s tools -p 'test_*.py'
```

Bibliothèque standard, aucun outillage supplémentaire — exécutable
aussi bien dans l'image d'outillage que sur l'hôte.

### Pour aller plus loin

- [README](README.md) — référence technique (architecture, commandes,
  modules, sécurité) ;
- `docs/developpeur/` — guides de contribution ;
- `agent/knowledge/project/` — knowledge du projet (architecture,
  errata, choix de conception).
