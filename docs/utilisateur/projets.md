# Piloter ses projets et ses instances

Chaque **projet géré** dans boilersuit dispose d'une **instance
OpenCode** spécifique et conteneurisée : son propre conteneur OpenCode,
son port spécifique, son `HOME` dédié (localisé dans `./opencode-home`),
ses modules (MCP). Les instances sont isolées : plusieurs projets
peuvent tourner en même temps sans interférence. L'essentiel du pilotage
tient en quelques commandes : `start`, `status`, `diagnose`, `stop`. La
référence des commandes : [commandes.md](../commandes.md).

## Démarrer, arrêter, redémarrer

- **Ajouter un projet et démarrer** (`boilersuit start <projet>`) —
  crée l'instance si elle n'existe pas (port, `HOME`, configuration),
  démarre le conteneur, puis vérifie le serveur OpenCode et les MCP. Un
  MCP non connecté n'interrompt pas : OpenCode reste utilisable, les
  indications de vérification sont affichées.
  Boilersuit est un environnement conçu pour travailler sur des projets
  dockerisés, utilisant Docker Compose : il s'appuie sur le conteneur
  applicatif du projet (service Compose `app` par défaut). Lorsque
  celui-ci est présent et lancé, boilersuit fonctionne en mode nominal ;
  sinon, il passe en **mode dégradé** (git, fichiers) — un avertissement
  est affiché, mais le démarrage n'est pas bloqué. Un projet dont la
  stack nomme autrement son service (ou son utilisateur d'exécution) se
  déclare dans `.env.d/<instance>.env`, clés `APP_SERVICE` / `APP_USER`.
- **Arrêter** (`stop`) — **temporaire** : le `HOME`, les sessions, la
  configuration et la réservation de port sont conservés. Un `start`
  ultérieur reprend la même instance.
- **Redémarrer** (`restart`) — redémarre puis revérifie serveur et MCP.
- **Oublier** (`forget`) — **destructif pour l'instance** : conteneur,
  projet Compose, `HOME` et port sont supprimés après confirmation
  explicite. Le projet source, lui, n'est jamais touché : un `start`
  ultérieur recrée une instance neuve.

## Où en est-on : `list`, `status` et `diagnose`

- **`list`** — liste l'ensemble des projets gérés dans boilersuit, avec
  un certain nombre d'informations de synthèse sur chaque projet.
- **`status`** — une synthèse plus détaillée que `list`, pour un projet
  donné : projet, conteneur applicatif, conteneur OpenCode, serveur,
  état des MCP.
- **`diagnose`** — un diagnostic détaillé, **sans rien modifier**, pour
  un projet donné : Docker, conteneur OpenCode, conteneur applicatif,
  serveur, `HOME`, état des serveurs MCP de l'outil. À utiliser **en
  premier** en cas de problème ([depannage.md](depannage.md)).

## Une instance isolée par projet

Chaque instance possède son conteneur, son nom Compose, son port, son
`HOME` et son état MCP — d'où la possibilité de faire tourner plusieurs
projets simultanément. Quelques repères :

- l'identité d'une instance est un **hash du chemin absolu** du projet
  (`nom-du-projet-985d7c`) : deux projets de même nom dans des
  répertoires différents ne se percutent jamais ;
- le **port** est alloué automatiquement (base `4096`, puis le premier
  libre) et conservé quand l'instance est arrêtée ; il n'est libéré que
  par `forget`. Ne pas supposer que le port est toujours `4096`, mais
  le vérifier avec la commande `status` ;
- **un projet est géré par un seul checkout de l'outil à la fois** —
  l'état est propre au checkout, le conteneur au chemin du projet.

## Accéder à l'instance

Le serveur OpenCode de chaque instance est accessible sur son port
dédié. Boilersuit a été réalisé pour travailler avec OpenCode en mode
graphique, deux clients sont possibles :

- **OpenCode Desktop** — à télécharger sur
  [opencode.ai/desktop](https://opencode.ai/desktop) (macOS, Windows,
  Linux ; aussi `brew install --cask opencode-desktop`). Choisir la
  version correspondant à celle du serveur OpenCode avec laquelle les
  conteneurs des projets ont été construits : `2.6.7` actuellement,
  version épinglée dans le `Dockerfile` (les versions d'OpenCode sont
  dans les [releases](https://github.com/anomalyco/opencode/releases)).
- **Le client web d'OpenCode** — servi par le même serveur, utilisable
  depuis un navigateur. `boilersuit pair <projet>` génère le lien
  d'appairage du projet : un wrapper de la commande
  [`opencode pair`](https://opencode.ai/docs/cli/commands/#pair), qui
  signe le navigateur ou l'app auprès du serveur (liens à usage unique,
  valables 5 minutes). Le fonctionnement du client web :
  [opencode.ai/docs/cli/web](https://opencode.ai/docs/cli/web/).

## Les alias de projets

Un certain nombre de commandes boilersuit prennent en paramètre le
chemin complet du projet. Pour ne pas retaper les chemins, les
commandes peuvent accepter un **alias** en substitution du chemin
complet :

```bash
# Utilisation du chemin complet
./boilersuit status /home/nom-utilisateur/workspace/nom-projet

# Ajout d'un alias
./boilersuit alias add nom-projet /home/nom-utilisateur/workspace/nom-projet

# Utilisation de l'alias à la place du chemin complet
./boilersuit status nom-projet
```

- le registre des alias se trouve dans `opencode-home/aliases.yaml`,
  mais ne doit pas être modifié à la main.

## Équiper le projet : les modules

Les fonctionnalités s'ajoutent par **modules**, projet par projet.
L'état des modules du projet se voit avec `boilersuit module list
<projet>` ; ce qu'est un module, l'activer ou le retirer, ses
prérequis — [modules.md](modules.md). La référence des commandes :
[commandes.md](../commandes.md) § Modules.

## Ajouter un fournisseur de modèles

Les fournisseurs de modèles ont leur guide : [providers.md](providers.md)
— en ajouter ou en retirer, les presets, les clés, l'héritage des
instances.

## Limiter les modèles IA d'un projet

Pour un projet sensible, certains modèles peuvent être déconseillés ou
proscrits — sans disparaître pour autant des autres projets.

- La configuration OpenCode est **propre au projet** (le
  `opencode.jsonc` de son instance) : un modèle peut y être retiré de la
  liste de sélection, ou un fournisseur entier y être bloqué. Le détail
  est dans la documentation OpenCode :
  [Modèles](https://opencode.ai/docs/models/),
  [Config](https://opencode.ai/docs/config/),
  [Policies](https://opencode.ai/docs/policies/).
- Cette configuration **oriente** le travail du projet : elle n'empêche
  pas de la rééditer. Un refus qui doit résister se pose dans la
  configuration managée ou Console (hors du projet).

## Pour aller plus loin

- Conduire une session : [session-de-travail.md](session-de-travail.md).
- Quand ça ne va pas : [depannage.md](depannage.md).
- Référence technique : [commandes.md](../commandes.md) § Image
  d'outillage (mode d'exécution) ; développer l'outil :
  [INSTALL-dev.md](../../INSTALL-dev.md).
- La documentation OpenCode :
  [opencode.ai/docs](https://opencode.ai/docs/) — dont la
  [configuration](https://opencode.ai/docs/config/), les
  [modèles](https://opencode.ai/docs/models/) et les
  [serveurs MCP](https://opencode.ai/docs/mcp-servers/).
