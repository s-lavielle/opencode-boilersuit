# Équiper un projet : assets et profils

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Vocabulaire détaillé :
> [../concepts.md](../concepts.md) § Les assets enfichables. Première
> rédaction : 2026-12-03.

## En bref

Un projet n'active que **ce dont il a besoin, rien de plus** : un asset
non activé n'existe pas pour lui. Quatre familles d'assets — **modules**,
**skills**, **règles**, **fragments de settings** — s'activent ou se
désactivent par projet. Les dépendances entre assets se gèrent d'elles-
mêmes : ce qui est bloqué reste « en attente » et s'installe quand la
condition est remplie. En session, ce qui est chargé dépend du **profil**
choisi en ouverture — un ensemble nommé d'assets selon le travail du jour.
Le détail des commandes reste dans le [README](../../README.md) ; le
mécanisme, dans [activation-assets.md](../developpeur/activation-assets.md).

## En détail

### Les quatre familles

| Famille | Ce que c'est | Exemples |
|---|---|---|
| **Module** | Un service et tout ce qui l'accompagne : outils MCP, consignes, installation — détail : [modules.md](modules.md) | `zereight/mcp-gitlab`, `boilersuit/project-runner`, `microsoft/playwright-mcp` |
| **Skill** | Une procédure que l'agent suit à la demande | `demarrer-session`, `ouvrir-fenetre` |
| **Règle** | Une consigne permanente de travail, toujours chargée | `commits`, `pilotage-session` |
| **Fragment de settings** | Un bout du schéma des settings du projet | `git-base`, `people` |

La frontière règle / skill tient à l'**invocation** : voulu à la demande
→ skill ; voulu présent sans y penser → règle. Et un asset ne porte
**jamais une valeur propre au projet** : les valeurs vivent dans les
settings ([settings-projet.md](settings-projet.md)).

### Activer ou désactiver

- La commande `boilersuit asset enable|disable <projet> <nom>` pose un
  **choix enregistré et stable** : une désactivation explicite ne revient
  pas aux synchronisations suivantes.
- Chaque famille a son **socle**, installé d'office ; le reste est
  optionnel et attend une activation. Un **module de socle** (indispensable
  à l'outillage) ne se désactive pas par erreur : la commande refuse, sauf
  demande explicite (`--force`).
- Ce qui est présent dans le projet mais **inconnu des catalogues** (skills
  ou règles personnels, copiés à la main) n'est jamais modifié ni supprimé.
- Pour vérifier : `asset list` (état par famille), `asset info <nom>`
  (le détail), `asset check` (diagnostic : en attente, prérequis).

### Dépendances et « en attente »

Un asset peut en appeler d'autres, **dans une seule direction** :

```text
settings ← module ← skill ← règle
```

- Un asset voulu dont une dépendance manque est **« en attente »** : pas
  installé, signalé, et il rejoint le projet dès que la dépendance est
  satisfaite — sans intervention.
- `enable` / `disable` ont deux sémantiques, au choix :
  - **sans `--cascade`** — l'élément nommé seul ; si quelque chose bloque,
    la commande s'arrête en l'expliquant. On ne casse rien, on ne tire
    rien : on garde la main (tirer un module a un coût) ;
  - **avec `--cascade`** — l'activation tire tout ce dont l'élément a
    besoin, le retrait retire tout ce qui s'appuie encore sur lui.
- Les **prérequis** d'un module (variables d'environnement, binaires,
  fichiers hôtes) sont une autre question : une contrainte d'environnement,
  signalée par `asset check`, pas une dépendance entre assets.

### Compétences : des alternatives, pas des doublons

Une **compétence** nomme une catégorie fonctionnelle (`forge`, `mailer`,
`browser`) : deux modules qui font la même chose sont des
**alternatives**, et le projet en choisit un fournisseur. Activer un
second fournisseur d'une compétence propose une **substitution motivée**
plutôt qu'une coexistence sans intérêt. Vue d'ensemble : `boilersuit
capability list <projet>`.

### Profils de session

Un **profil** est un ensemble nommé d'assets, chargés **ensemble** dans la
session selon le travail demandé (développement, revue, gestion de
projet…). Ce n'est pas un asset : c'est une graine, dont la charge est la
fermeture de dépendances de ses assets.

- **Le choix** se fait en ouverture de session, une seule fois
  ([session-de-travail.md](session-de-travail.md), §1) ; une reprise
  conserve le profil actif, seul un changement explicite relance la
  question.
- **La disponibilité** se gère par projet : `profile enable|disable`
  décide quels profils entrent dans la question d'ouverture (sans choix
  enregistré, tous le sont). `profile list` et `profile info` décrivent
  ce que chacun charge.
- **Nuance** : le profil charge un *contexte* (textes de règles, skills,
  consignes de modules) ; il n'active pas un module inactif — ses outils
  restent absents tant qu'il n'est pas activé au projet.

### Deux espaces de contenu

Les assets viennent de deux **sources** : **générique** (les catalogues du
dépôt — ce qui sert à n'importe qui) et **entreprise** (`entreprise/` —
ce qui est transverse à l'entreprise). Même gestion des deux côtés, seul
le nom de la source change dans `asset list`. Le spécifique d'un projet,
lui, ne va jamais dans un asset : il vit dans `agent/knowledge/` du
projet.

## Pour aller plus loin

- Les modules : [modules.md](modules.md) — ce qu'un module embarque
  (MCP, logiciel, montage) et ce que fait son activation.
- Les settings : [settings-projet.md](settings-projet.md).
- Le mécanisme d'activation : [../developpeur/activation-assets.md](../developpeur/activation-assets.md).
- Commandes complètes : [README.md](../../README.md) § Règles, § Modules,
  § Skills, § Dépendances, § Profils de session.
