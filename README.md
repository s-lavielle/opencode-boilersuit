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
- **la base des commandes** — `boilersuit` pour piloter tout cela :
  cycle de vie des instances, modules, diagnostic, appairage.

## La philosophie de l'outil

### Simple à installer, simple à redéployer

- **Intégralement dockerisé, déployé rapidement.** Le socle s'installe
  pas à pas ([INSTALL.md](INSTALL.md)) et chaque projet reçoit son
  instance automatiquement — port, `HOME`, configuration — sans réglage
  manuel.
- **Des outils éprouvés, un paramétrage qui se remonte.** Des composants
  connus (OpenCode, Docker) et une configuration de référence
  resynchronisable : l'ensemble se redéploie facilement sur un autre
  poste et se maintient dans la durée.

### Un outil de travail en commun

- **Tout le cycle du projet, toutes les personnes concernées.**
  Conception, suivi, développement, revue, communication : l'outil
  accompagne le projet de bout en bout et s'adresse à quiconque y
  collabore — pas aux seuls développeurs.
- **Les outils normaux du travail.** Git, l'IDE, la forge, le
  navigateur, Docker : l'outil s'y ajoute, il ne les remplace pas — ce
  que vous savez faire avec eux reste valable.
- **Un cadre mixte IA / non-IA.** Le rapport à l'IA varie d'une personne
  à l'autre : le cadre reste accessible et respectueux des pratiques
  humaines, pour travailler avec l'agent comme sans lui.

### Un cadre de travail clair

- **Un projet = un poste de travail isolé.** Chaque projet géré reçoit
  son instance (conteneur, port, `HOME`, MCP) : les projets ne se
  marchent pas dessus, et plusieurs tournent en même temps.
- **Une session = un projet, un sujet.** Un périmètre clair, un travail
  visible (pas de tunnel, pas de blocage caché).
- **L'agent n'agit que sur son périmètre.** Il travaille dans le projet
  monté de son instance ; la stack Docker du projet lui reste étrangère
  (il ne la modifie jamais), et les commandes hôtes passent par des
  alias pré-déclarés — jamais de commande libre sur votre machine.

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

1. [projets.md](docs/utilisateur/projets.md) — piloter ses projets et
   ses instances.
2. [session-de-travail.md](docs/utilisateur/session-de-travail.md) —
   conduire une session de travail.
3. [depannage.md](docs/utilisateur/depannage.md) — quand ça ne va pas.

Sommaire des guides :

- [projets.md](docs/utilisateur/projets.md) — piloter ses projets et ses
  instances (démarrer, arrêter, statut, diagnostic, alias, plusieurs
  projets, appairage).
- [surcharges.md](docs/utilisateur/surcharges.md) — adapter la
  configuration OpenCode d'une instance : la surcharge
  `opencode.surcharge.jsonc`, type par type.
- [session-de-travail.md](docs/utilisateur/session-de-travail.md) — une
  session de travail : ce qu'elle peut faire, comment elle se conduit.
- [variables-environnement.md](docs/utilisateur/variables-environnement.md)
  — les jetons et clés à configurer (fournisseurs de modèles, modules).
- [modules.md](docs/utilisateur/modules.md) — ce qu'est un module (un
  MCP et tout ce qu'il lui faut) : activer ou retirer une
  fonctionnalité.
- [runners.md](docs/utilisateur/runners.md) — les runners : exécutions
  dans le conteneur applicatif, alias de commandes hôtes.
- [commandes.md](docs/commandes.md) — la référence des commandes.
- [depannage.md](docs/utilisateur/depannage.md) — cas courants
  (l'installation reste dans [INSTALL.md](INSTALL.md)).

## Commandes

```text
./boilersuit <commande> <projet>
```

`<projet>` est un chemin de répertoire ou un alias enregistré (`alias`).
Le tableau des commandes, le détail par famille (configuration,
providers, modules, alias, outillage) et les exemples :
[docs/commandes.md](docs/commandes.md).

## La configuration des instances

L'`opencode.jsonc` d'une instance est un **artefact résolu**, pas une
copie du gabarit : à chaque amorçage (`start`/`restart`) et à chaque
changement d'état (`module enable|disable`, `provider add|remove`),
trois couches sont fusionnées — la dernière ayant le dernier mot :

1. **base** — `config/opencode.jsonc` du dépôt, lu à jour (jamais copié) ;
2. **modules actifs** — MCP, plugins et règles des modules de l'instance ;
3. **surcharge** — `opencode.surcharge.jsonc`, écrit à la main, que
   l'outil ne touche jamais.

Toute personnalisation d'instance vit dans la surcharge (ajout,
surcharge d'une option, `$append` pour compléter une liste) :
[docs/utilisateur/surcharges.md](docs/utilisateur/surcharges.md) détaille
chaque type. Ne jamais éditer l'artefact — il est réécrit à chaque
résolution. Les commandes `config resolve|explain` :
[docs/commandes.md](docs/commandes.md) § Configuration des instances.

## Providers d'inférence

Le gabarit `config/opencode.jsonc` n'embarque **aucune API d'inférence** :
l'installation reste vanilla, chacun connecte ses comptes comme dans
OpenCode nu (`/connect`, `opencode auth login`). Les fournisseurs de
modèles s'ajoutent à la demande, dans la clé `providers` de la base —
la commande résout aussitôt la configuration des instances
enregistrées, qui en héritent (un redémarrage l'applique).

Les clés passent toujours par une variable d'environnement
(`--api-key-env <VAR>`, ou celle du preset) : jamais de secret dans le
gabarit, qui est versionné. Variables à déclarer sur l'hôte :
[INSTALL.md § 1.3](INSTALL.md). Les commandes `provider add|list|remove`
et les presets : [docs/commandes.md](docs/commandes.md) § Providers
d'inférence.

## Modules

Les fonctionnalités sont des **modules** activables projet par projet, en
topologie **`auteur/bibliotheque`** : le nom d'un module est son chemin
(`modules/<auteur>/<bibliotheque>/`, ex. `zereight/mcp-gitlab`), qui dit
d'où vient le MCP embarqué. Un module porte, selon les cas : un ou
plusieurs serveurs MCP (`mcp.jsonc`), un fragment Compose (`compose.yaml`,
sidecars), un script d'installation image (`image/install.sh`), des règles
de session (`rules/`), un diagnostic (`check.sh`).

- les modules de **socle** (`default: true`, les deux runners) sont
  actifs d'office ; leur désactivation est refusée sauf `--force` ;
- leurs **règles de session** sont livrées dans le champ `instructions`
  du `opencode.jsonc` de l'instance, leurs copies vivent dans le `HOME`
  de l'instance ;
- les **prérequis** (variables, fichiers hôtes déclarés par le module)
  sont vérifiés au `diagnose` et signalés à l'activation — les binaires
  déclarés s'installent dans l'image au build ;
- les **compétences** (`capability list`, ex. `forge`, `mailer`) :
  deux modules couvrant la même compétence sont des alternatives —
  l'activation d'un second propose une substitution motivée.

Les commandes `module …` (dont `--cascade` et le couple
`build`/`restart` après un changement) :
[docs/commandes.md](docs/commandes.md) § Modules. Les jetons et clés à
configurer (fournisseurs de modèles, modules) :
[docs/utilisateur/variables-environnement.md](docs/utilisateur/variables-environnement.md).

## Les runners

Les deux runners de socle (`boilersuit/project-runner`,
`boilersuit/host-runner`) portent les exécutions de la session :
commandes dans le conteneur applicatif, alias de commandes hôtes
pré-déclarés. Besoins, usages et déclaration des commandes :
[docs/utilisateur/runners.md](docs/utilisateur/runners.md).

## Instances

Chaque projet géré possède une instance : conteneur Compose
`opencode-<nom>-<hash>`, port dédié, HOME dédié, fichier d'environnement
`.env.d/<id>.env`. Les registres (`opencode-home/`, `.env.d/`) sont
locaux, jamais versionnés. Ce fichier est généré : la configuration à la
main se limite aux jetons et clés
([docs/utilisateur/variables-environnement.md](docs/utilisateur/variables-environnement.md)).
`boilersuit list` donne l'état de toutes les instances.

## Mode d'exécution

La CLI `boilersuit` et les runners tournent **toujours** dans l'image
d'outillage (`./boilersuit outillage build` — bootstrap en `docker build`
direct tant qu'elle est absente) ; rien à installer sur l'hôte, pas même
Python. Le développement de l'outil lui-même :
[INSTALL-dev.md](INSTALL-dev.md).

## Coutures d'extension

Le socle est autonome, mais deux points d'accroche permettent à un
outillage externe de le compléter sans le modifier :

- **`compose.d/*.yaml`** — fragments Compose fusionnés au compose de
  base, **en plus** des fragments des modules actifs (sidecars,
  services additionnels) ;
- **`config.d/hooks/post-sync`** — script exécuté à chaque
  resynchronisation (`start`/`restart`) avec l'identité de l'instance
  en environnement
  (`OPENCODE_PROJECT`, `OPENCODE_HOME`, `OPENCODE_PORT`,
  `OPENCODE_CONFIG_DIR`) : un outil y branche sa génération de config.

Aucun des deux n'existe par défaut : leur absence change rien au
comportement du socle.

## Développement

Voir [INSTALL-dev.md](INSTALL-dev.md) — environnement de dev, tests,
montée de version d'OpenCode.
