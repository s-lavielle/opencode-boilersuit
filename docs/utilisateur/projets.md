# Piloter ses projets et ses instances

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Première rédaction : 2026-12-03.
> Adaptée au socle : 2026-12-18.

## En bref

Un **projet géré** reçoit une **instance** : son poste de travail OpenCode
à lui — conteneur, port, `HOME` dédié, ses MCP. Les instances sont
isolées : plusieurs projets tournent en même temps sans interférence.
L'essentiel du pilotage tient en trois gestes : `start` (démarrer,
l'instance est créée si besoin), `status` (où en est-on) et `diagnose`
(quand ça ne va pas). `stop` est temporaire, `forget` supprime
l'instance — jamais le projet source. La référence des commandes :
[commandes.md](../commandes.md).

## En détail

### Les notions

- **Projet géré** — le projet source pour lequel l'outil fournit un
  poste de travail ; son checkout est monté en écriture dans son
  conteneur.
- **Instance** — le poste de travail du projet : un conteneur Docker, un
  port HTTP, un répertoire `HOME` OpenCode dédié, ses MCP.
- **Session** — une conversation OpenCode dans une instance ; elle
  travaille sur le projet de l'instance
  ([session-de-travail.md](session-de-travail.md)).

### Démarrer, arrêter, redémarrer

- **Démarrer** (`boilersuit start <projet>`) — crée l'instance si elle
  n'existe pas (port, `HOME`, configuration), démarre le conteneur, puis
  vérifie le serveur OpenCode et les MCP. Un MCP non connecté
  n'interrompt pas : OpenCode reste utilisable, les indications de
  vérification sont affichées.
- **Le conteneur applicatif du projet** (service Compose `app` par
  défaut) est le mode nominal : s'il n'est pas lancé, le poste fonctionne
  en **mode dégradé** (git, fichiers) — un avertissement, jamais un
  blocage. Un projet dont la stack nomme autrement son service (ou son
  utilisateur d'exécution) le déclare dans `.env.d/<instance>.env`, clés
  `APP_SERVICE` / `APP_USER` (préservées à la réécriture).
- **Arrêter** (`stop`) — **temporaire** : le `HOME`, les sessions, la
  configuration et la réservation de port sont conservés. Un `start`
  ultérieur reprend la même instance.
- **Redémarrer** (`restart`) — redémarre puis revérifie serveur et MCP.
- **Oublier** (`forget`) — **destructif pour l'instance** : conteneur,
  projet Compose, `HOME` et port sont supprimés après confirmation
  explicite. Le projet source, lui, n'est jamais touché : un `start`
  ultérieur recrée une instance neuve.

### Où en est-on : `status` et `diagnose`

- **`status`** — la vue courte : projet, conteneur applicatif, conteneur,
  serveur, état des MCP.
- **`diagnose`** — la vérification détaillée, **sans rien modifier** :
  Docker, conteneur OpenCode, conteneur applicatif, serveur, `HOME`, état
  des serveurs MCP du socle. Recommandée **en premier** en cas de
  problème ([depannage.md](depannage.md)).

La règle de diagnostic : **isoler avant de modifier** — la chaîne se
vérifie couche par couche, du plus bas vers le plus haut, et un test
simple qui isole le problème vaut mieux qu'une reconstruction.

### Une instance isolée par projet

Chaque instance possède son conteneur, son nom Compose, son port, son
`HOME` et son état MCP — d'où la possibilité de faire tourner plusieurs
projets simultanément. Quelques repères :

- l'identité d'une instance est un **hash du chemin absolu** du projet
  (`refonte-stgs-985d7c`) : deux projets de même nom dans des
  répertoires différents ne percutent jamais ;
- le **port** est alloué automatiquement (base `4096`, puis le premier
  libre) et conservé quand l'instance est arrêtée ; il n'est libéré que
  par `forget`. Ne pas supposer que le port est toujours `4096` :
  `status` le donne ;
- **un projet est géré par un seul checkout de l'outil à la fois** —
  l'état est propre au checkout, le conteneur au chemin du projet.

### Accéder à l'instance

Le serveur OpenCode de chaque instance est accessible sur son port
dédié — OpenCode Desktop ou navigateur doit pointer vers le serveur du
projet voulu. Un client externe (Desktop, app) se connecte via le lien
d'appairage (`boilersuit pair <projet>`).

### Les alias de projets

Pour ne pas retaper les chemins, les commandes acceptent un **alias** en
plus du chemin complet :

```bash
./boilersuit alias add stgs /home/slavielle/workspace/selectour
./boilersuit status stgs
```

Règles de résolution :

- un **vrai répertoire gagne toujours** sur un alias : jamais de
  substitution surprise ;
- la cible doit exister au moment de l'ajout (une faute de frappe se
  verrait trop tard) ;
- un alias inconnu ne devine pas : l'erreur liste les alias enregistrés ;
- le registre (`opencode-home/aliases.yaml`, local) est réécrit
  intégralement : un commentaire ajouté à la main n'y survit pas.

### Équiper le projet : les modules

Les fonctionnalités sont des **modules** activables projet par projet, en
topologie `auteur/bibliotheque` (ex. `zereight/mcp-gitlab`) : serveurs
MCP, sidecars, installations image, règles de session. La référence des
commandes : [commandes.md](../commandes.md) § Modules.

- `boilersuit module list <projet>` — l'état : actif, inactif, ou **en
  attente** (une dépendance manque : `boilersuit module check` dit laquelle) ;
- `boilersuit module enable <projet> <module>` — l'activation dit ce
  qu'elle implique (rebuild image, restart, prérequis à fournir comme un
  jeton ou un fichier hôte) ; `--cascade` tire aussi les dépendances ;
- après une activation qui touche l'image ou le compose : `build` puis
  `restart` — sinon le module n'apparaît pas ;
- `boilersuit module disable <projet> <module>` — les modules de **socle**
  (les deux runners) refusent la désactivation sauf `--force` : ils sont
  indispensables au fonctionnement de l'outil.

### Ajouter un fournisseur de modèles

Le gabarit n'embarque **aucune API d'inférence** : à l'installation, la
configuration est celle normale d'OpenCode (comptes reliés par
`/connect` ou `opencode auth login`). Un fournisseur s'ajoute à la
demande, dans le gabarit du dépôt :

```bash
./boilersuit provider add mimo --preset mimo        # presets : mimo, ovhcloud, openai-compatible
./boilersuit provider add acme --base-url https://… # ou saisie libre (--api-key-env, --model…)
./boilersuit provider list
```

Les instances créées ensuite en héritent ; les instances existantes
gardent leur copie, jamais écrasée — un ajout leur est alors fait à la
main, dans le `opencode.jsonc` de l'instance. Clés et variables :
[variables-environnement.md](variables-environnement.md),
[INSTALL.md](../../INSTALL.md) § 1.3.

### Limiter les modèles IA d'un projet

Pour un projet sensible, certains modèles peuvent être déconseillés ou
proscrits — sans disparaître pour autant des autres projets.

- La configuration OpenCode est **propre au projet** (le
  `opencode.jsonc` de son instance) : un modèle peut y être retiré de la
  liste de sélection, ou un fournisseur entier y être bloqué. Le détail
  est dans la documentation OpenCode :
  [Modèles](https://opencode.ai/docs/models),
  [Config](https://opencode.ai/docs/config),
  [Policies](https://opencode.ai/docs/policies).
- Cette configuration **oriente** le travail du projet : elle n'empêche
  pas de la rééditer. Un refus qui doit résister se pose dans la
  configuration managée ou Console (hors du projet).

## Pour aller plus loin

- Conduire une session : [session-de-travail.md](session-de-travail.md).
- Quand ça ne va pas : [depannage.md](depannage.md).
- Référence technique : [commandes.md](../commandes.md),
  [README.md](../../README.md) § Instances, § Mode d'exécution.
