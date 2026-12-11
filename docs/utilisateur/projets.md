# Piloter ses projets et ses instances

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Vocabulaire partagé :
> [../concepts.md](../concepts.md). Première rédaction : 2026-12-03.
> Mise à jour : 2026-12-11 — section « Limiter les modèles IA d'un
> projet ».

## En bref

Un **projet géré** reçoit une **instance** : son poste de travail OpenCode
à lui — conteneur, port, `HOME` dédié, ses MCP. Les instances sont
isolées : plusieurs projets tournent en même temps sans interférence.
L'essentiel du pilotage tient en trois gestes : `start` (démarrer,
l'instance est créée si besoin), `status` (où en est-on) et `diagnose`
(quand ça ne va pas). `stop` est temporaire, `forget` supprime
l'instance — jamais le projet source. La référence des commandes reste
le [README](../../README.md) § Gestion des projets.

## En détail

### Les notions

- **Projet géré** — le projet source pour lequel l'outil fournit un
  poste de travail ; son checkout est monté en écriture dans son
  conteneur.
- **Instance** — le poste de travail du projet : un conteneur Docker, un
  port HTTP, un répertoire `HOME` OpenCode dédié, ses MCP.
- **Session** — une conversation OpenCode dans une instance ; elle
  travaille sur le projet de l'instance ([session-de-travail.md](session-de-travail.md)).

### Démarrer, arrêter, redémarrer

- **Démarrer** (`boilersuit start <projet>`) — crée l'instance si elle
  n'existe pas (port, `HOME`, configuration), démarre le conteneur, puis
  vérifie le serveur OpenCode et les MCP. Un MCP non connecté (le GitLab
  typiquement) n'interrompt pas : OpenCode reste utilisable, les
  indications de vérification sont affichées.
- **Le conteneur applicatif du projet** (service Compose `app`, voir
  [settings-projet.md](settings-projet.md)) est le mode nominal : s'il
  n'est pas lancé, le poste fonctionne en **mode dégradé** (git,
  fichiers, verrou d'essai) — un avertissement, jamais un blocage.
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
  Docker, conteneurs, serveur, `HOME`, jeton GitLab (présence et
  injection), MCP, identifiants mail. Recommandée **en premier** en cas
  de problème ([depannage.md](depannage.md)).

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
  l'état est propre au checkout, le conteneur au chemin du projet ;
- le **jeton d'accès GitLab est partagé** entre les instances : un seul
  fichier hôte, posé une fois
  ([module-gitlab.md](module-gitlab.md)).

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
./boilersuit validate-settings stgs
```

Règles de résolution :

- un **vrai répertoire gagne toujours** sur un alias : jamais de
  substitution surprise ;
- la cible doit exister au moment de l'ajout (une faute de frappe se
  verrait trop tard) ;
- un alias inconnu ne devine pas : l'erreur liste les alias enregistrés ;
- le registre (`opencode-home/aliases.yaml`, local) est réécrit
  intégralement : un commentaire ajouté à la main n'y survit pas.

### Limiter les modèles IA d'un projet

Pour un projet sensible, certains modèles peuvent être déconseillés ou
proscrits — sans disparaître pour autant des autres projets.

- La configuration OpenCode est **propre au projet** : un modèle peut y
  être retiré de la liste de sélection, ou un fournisseur entier y être
  bloqué. Le détail est dans la documentation OpenCode :
  [Modèles](https://opencode.ai/docs/models),
  [Config](https://opencode.ai/docs/config),
  [Policies](https://opencode.ai/docs/policies).
- Cette configuration **oriente** le travail du projet : elle n'empêche
  pas de la rééditer. Un refus qui doit résister se pose dans la
  configuration managée ou Console (hors du projet).
- La déclaration dans les settings du projet n'existe pas encore :
  c'est une piste d'évolution.

## Pour aller plus loin

- Conduire une session : [session-de-travail.md](session-de-travail.md).
- Équiper le projet : [assets.md](assets.md).
- Les settings : [settings-projet.md](settings-projet.md).
- Quand ça ne va pas : [depannage.md](depannage.md).
- Référence technique : [README.md](../../README.md) § Gestion des
  projets, § Identification des instances, § Ports, § Cycle de vie.
