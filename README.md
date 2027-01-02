# opencode-boilersuit

Boilersuit est un environnement dockerisé pour OpenCode, destiné à des
projets eux-mêmes exécutés dans un conteneur applicatif Docker.

Il permet :

- un déploiement simple et rapide d'un environnement OpenCode ;
- une utilisation isolée d'OpenCode dans les conteneurs, ce qui
  sécurise l'hôte ;
- un environnement agentique qui peut être installé installé en local ou sur un serveur ;
- une installation simple des MCP (modules).

Structure :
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

## Ce que contient l'outil

- **le conteneur principal OpenCode** — un par projet, port HTTP dédié,
  HOME dédié (`opencode-home/<instance>/`), projet monté exclusivement ;
- **le système de modules** — des fonctionnalités activables projet par
  projet (MCP, sidecars, installations image, règles de session) en
  topologie `auteur/bibliotheque` (ex. `zereight/mcp-gitlab`) ;
- **runner-app** (`boilersuit/project-runner`) — serveur MCP qui exécute
  des commandes dans le **conteneur applicatif** du projet (service `app`)
  via son outil `run` ;
- **runner-host** (`boilersuit/host-runner`) — serveur MCP d'**alias de
  commandes hôtes pré-déclarés** (famille de confiance `boilersuit.*` +
  commandes déclarées : `host-runner/commands/`, `host-commands.yaml`,
  `host-commands.d/`) — jamais de shell libre sur l'hôte ;
- **le conteneur python autonome** (`Dockerfile.outillage`) — image
  d'exécution de la CLI `boilersuit` et des runners (mode `container`) ;
- **la base des commandes** — `boilersuit` pour piloter l'ensemble :
  cycle de vie des instances, modules, diagnostic, appairage.

## Installation

Voir [INSTALL.md](INSTALL.md) — prérequis, jetons, images, premier
démarrage. En raccourci :

```bash
git clone <url-du-dépôt> ~/opencode-boilersuit
cd ~/opencode-boilersuit
./install.sh
```

## Documentation

Guides d'usage : [docs/](docs/index.md). Parcours de lecture :

- [projets.md](docs/utilisateur/projets.md) — piloter ses projets et ses
  instances (démarrer, arrêter, statut, diagnostic, alias, plusieurs
  projets, appairage).
- [installation-client.md](docs/utilisateur/installation-client.md) —
  installer ou mettre à jour le client graphique (OpenCode Desktop) :
  la procédure normalisée.
- [surcharges.md](docs/utilisateur/surcharges.md) — adapter la
  configuration OpenCode d'une instance : la surcharge
  `opencode.surcharge.jsonc`, type par type.
- [session-de-travail.md](docs/utilisateur/session-de-travail.md) — une
  session de travail : ce qu'elle peut faire, comment elle se conduit.
- [variables-environnement.md](docs/utilisateur/variables-environnement.md)
  — les jetons et clés à configurer (fournisseurs de modèles, modules).
- [providers.md](docs/utilisateur/providers.md) — les fournisseurs de
  modèles : en ajouter ou en retirer, les clés, l'héritage des
  instances.
- [modules.md](docs/utilisateur/modules.md) — ce qu'est un module (un
  MCP et tout ce qu'il lui faut) : activer ou retirer une
  fonctionnalité.
- [runners.md](docs/utilisateur/runners.md) — les runners : exécutions
  dans le conteneur applicatif, alias de commandes hôtes.
- [commandes.md](docs/commandes.md) — la référence des commandes.
- [depannage.md](docs/utilisateur/depannage.md) — cas courants
  (l'installation reste dans [INSTALL.md](INSTALL.md)).

## Démarrage rapide

De l'installation à la première session :

1. **Installer l'outil** — les commandes sont dans
   [§ Installation](#installation) ; prérequis, jetons et premier
   démarrage : [INSTALL.md](INSTALL.md).
2. **Démarrer le poste de travail d'un projet** — l'instance (conteneur,
   port, `HOME`) est créée au premier lancement :
   ```bash
   ./boilersuit start /chemin/du/projet
   ./boilersuit status /chemin/du/projet
   ```
   Pour ne plus retaper les chemins :
   `./boilersuit alias add mon-projet /chemin/du/projet`.
3. **Ouvrir une session de travail** — OpenCode Desktop se connecte au
   serveur du projet ; le lien d'appairage :
   `./boilersuit pair <projet>`. La conduite d'une session :
   [session-de-travail.md](docs/utilisateur/session-de-travail.md).
4. **Le quotidien** — arrêter, redémarrer, diagnostiquer, ajouter un
   module ou un fournisseur de modèles :
   [projets.md](docs/utilisateur/projets.md) ; la référence des
   commandes : [docs/commandes.md](docs/commandes.md).
