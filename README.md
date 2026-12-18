# opencode-boilersuit — le socle

Configuration locale permettant d'utiliser **OpenCode Desktop** comme
interface graphique, avec le serveur OpenCode exécuté dans un conteneur
Docker dédié à chaque projet.

Ce dépôt est le **socle** : les conteneurs, les runners et les commandes
de pilotage — rien de plus. Il est volontairement petit : chaque collègue
peut le cloner, l'installer et démarrer ses projets sans connaître
d'autre mécanisme.

```text
                        Hôte (Ubuntu)
                             │
                ┌────────────┴────────────┐
                │                         │
         OpenCode Desktop            relais hôtes
                │ HTTP                 (urlrelay, hostrelay)
                ▼
       ┌─────────────────────┐
       │  conteneur OpenCode │      conteneur applicatif du projet
       │  (1 par projet)     │      (service `app`)
       │                     │             ▲
       │  ├─ project-runner ─┼── socket ───┤  exécute `run` dans `app`
       │  └─ host-runner ────┼── socket ───┘  exécute les alias
       └─────────────────────┘                 host-commands.yaml
                             │
                    image d'outillage (Python)
                    exécute la CLI boilersuit
                    et les deux runners
```

## Ce que contient le socle

- **le conteneur principal OpenCode** — un par projet, port HTTP dédié,
  HOME dédié (`opencode-home/<instance>/`), projet monté exclusivement ;
- **runner-app** (`project-runner/`) — serveur MCP qui exécute des
  commandes dans le **conteneur applicatif** du projet (service `app`)
  via son outil `run` ;
- **runner-host** (`host-runner/`) — serveur MCP d'**alias de commandes
  hôtes pré-déclarés** (catalogue `host-commands.yaml` du projet + famille
  de confiance `boilersuit.*`) — jamais de shell libre sur l'hôte ;
- **le conteneur python autonome** (`Dockerfile.outillage`) — image
  d'exécution de la CLI `boilersuit` et des runners (mode `container`) ;
- **la base des commandes** — `boilersuit` pour piloter tout cela :
  cycle de vie des instances, diagnostic, relais git/URL, appairage.

## Installation

Voir [INSTALL.md](INSTALL.md) — prérequis, jetons, images, premier
démarrage. En raccourci :

```bash
git clone <url-du-dépôt> ~/opencode-boilersuit
cd ~/opencode-boilersuit
./install.sh
```

Guides d'usage : [docs/](docs/) — piloter ses projets et ses sessions,
dépannage.

## Commandes

```text
./boilersuit <commande> <projet>
```

`<projet>` est un chemin de répertoire ou un alias enregistré (`alias`).

| Commande | Rôle |
|---|---|
| `start` / `stop` / `restart` | cycle de vie du conteneur OpenCode et des runners |
| `build` | reconstruit l'image Docker du conteneur OpenCode |
| `status` / `list` / `diagnose` | état d'une instance / de toutes les instances / diagnostic complet |
| `pair` | génère un lien d'appairage pour OpenCode Desktop |
| `opencode <projet> …` | relaie une commande de la CLI OpenCode dans le conteneur |
| `open-url` | ouvre une URL dans le navigateur par défaut (relais hôte) |
| `git-push` | publie une branche vers le dépôt distant (identité SSH de l'utilisateur) |
| `hostcheck` | valide le catalogue `host-commands.yaml` du projet |
| `sync` | resynchronise la configuration commune de l'instance |
| `forget` | supprime une instance (jamais le projet source) |
| `outillage build` | construit l'image d'outillage (mode container) |
| `runtime [host\|container\|status]` | mode d'exécution du checkout |
| `alias list\|add\|remove` | alias de projets (noms courts pour les chemins) |

## Les runners

### project-runner — le conteneur applicatif

L'outil `run` exécute une commande dans le conteneur applicatif du projet
(service Compose `app`, utilisateur `app` par défaut — surcharge possible
via `APP_SERVICE` / `APP_USER` dans `.env.d/<instance>.env`, préservée à
la réécriture).

Le conteneur applicatif est le mode **nominal** : il appartient à la
stack Docker du projet, que l'agent ne modifie jamais. Sans lui, la
session bascule en **mode dégradé** (git, fichiers) et le signale —
exécutions dans `app` indisponibles.

### host-runner — les alias hôtes

L'agent n'exécute jamais de commande libre sur l'hôte : il invoque des
alias nommés (`host_list` / `host_run`), en fournissant uniquement des
valeurs de paramètres validées (énumération, format), exécutées sans
shell et journalisées.

Deux sources d'alias :

- **`host-commands.yaml`** à la racine du projet géré — catalogue
  déclaratif (voir `hostcheck` pour le valider) ;
- **la famille de confiance `boilersuit.*`** (embarquée) :
  `boilersuit.list`, `boilersuit.git.push`, `boilersuit.web.open`.

## Instances

Chaque projet géré possède une instance : conteneur Compose
`opencode-<nom>-<hash>`, port dédié, HOME dédié, fichier d'environnement
`.env.d/<id>.env`. Les registres (`opencode-home/`, `.env.d/`) sont
locaux, jamais versionnés. `boilersuit list` donne l'état de toutes les
instances.

## Modes d'exécution

- **container** (nominal) — la CLI `boilersuit` et les runners tournent
  dans l'image d'outillage (`./boilersuit outillage build`, puis
  `./boilersuit runtime container`) ; rien à installer sur l'hôte ;
- **host** (développement) — même code, exécuté par le Python de l'hôte ;
  voir [INSTALL-dev.md](INSTALL-dev.md).

## Coutures d'extension

Le socle est autonome, mais deux points d'accroche permettent à un
outillage externe de le compléter sans le modifier :

- **`compose.d/*.yaml`** — fragments Compose fusionnés au compose de base
  (sidecars, services additionnels) ;
- **`config.d/hooks/post-sync`** — script exécuté par `boilersuit sync`
  avec l'identité de l'instance en environnement
  (`OPENCODE_PROJECT`, `OPENCODE_HOME`, `OPENCODE_PORT`,
  `OPENCODE_CONFIG_DIR`) : un outil y branche sa génération de config.

Aucun des deux n'existe par défaut : leur absence change rien au
comportement du socle.

## Développement

Voir [INSTALL-dev.md](INSTALL-dev.md) — environnement de dev, tests,
montée de version d'OpenCode.
