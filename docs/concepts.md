# Concepts et vocabulaire

> Première rédaction : 2026-11-24. Glossaire des notions d'opencode-boilersuit.
> Chaque entrée renvoie à la référence détaillée (README, `agent/knowledge/`).

## En bref

opencode-boilersuit habille chaque projet d'un **poste de travail OpenCode**
complet et isolé. Ce glossaire fixe le sens des mots du projet : le poste de
travail lui-même, les **assets enfichables** (ce qu'on branche sur un projet),
les **profils de session** (ce qu'on charge pour travailler), le **contexte
projet**, le répertoire **`agent/`**, et le vocabulaire **git des lots de
travail** (worktrees, fenêtres, verrou).

Quand une notion vous échappe, cherchez-la ici ; le détail est ailleurs.

---

## 1. Le poste de travail

| Terme | Définition |
|---|---|
| **Projet géré** | Projet source pour lequel opencode-boilersuit fournit un poste de travail. Son checkout est monté (en écriture) dans son conteneur. |
| **Instance** | Le poste de travail d'un projet : un conteneur Docker, un port HTTP, un répertoire `HOME` OpenCode dédié, ses MCP. Les instances fonctionnent simultanément, une par projet. |
| **Session** | Une conversation OpenCode dans une instance. Une session travaille sur **un projet, un sujet** (règle `perimetre-projet`). |
| **`boilersuit`** | La commande de référence du projet (ex-`opencode-project-py`) : gestion des projets, des assets, des profils, des worktrees, du contexte. |
| **Source de contenu** | Racine dont les assets tirent leur provenance : `generique` (le dépôt lui-même, conventions universelles) et `entreprise/` (assets transverses à l'entreprise). Un nom d'asset est unique entre les sources. |

Référence : [README](../README.md) § Architecture, § Identification des instances.

---

## 2. Les assets enfichables

Un **asset** est une fonctionnalité enfichable : on branche ce dont le projet
a besoin, rien de plus. Un asset **non activé n'existe pas** pour le projet.
Quatre familles :

| Famille | Définition | Exemples |
|---|---|---|
| **Module** | Un service et tout ce qui l'accompagne : outils MCP, consignes, installation (souvent un coût infrastructure — rebuild, restart). | `gitlab`, `github`, `project-runner`, `playwright`, `mail-mini` |
| **Skill** | Une procédure que l'agent suit à la demande. | `demarrer-session`, `ouvrir-fenetre`, `sauve-context`, `fin-session` |
| **Règle** | Une consigne permanente de travail, chargée dans le contexte de l'agent. | `commits`, `pilotage-session`, `style-doc` |
| **Fragment de contexte** | Un bout du schéma de validation du contexte projet : il décrit une partie du `project-context.yaml` (le dépôt GitLab, les branches, les personnes…) et n'est validé que s'il est activé. | `git-base`, `people`, `exchange-dir` |

Autres notions liées :

| Terme | Définition |
|---|---|
| **Socle** (`default: true`) | Asset installé d'office sur toute instance, activable ou non par projet. |
| **Activation** | `boilersuit asset enable|disable <projet> <nom>` — décide ce qui est copié dans l'instance et listé dans son contexte. Un **manifeste** (`<config-dir>/rules.yaml`, `skills.yaml`, `modules.yaml`, `contexts.yaml`) garde l'état voulu. |
| **État voulu / actif / installé** | *Voulu* : inscrit au manifeste. *Installé/actif* : le fichier présent dans l'instance fait foi (les assets personnels hors catalogue comptent comme actifs). |
| **« En attente »** | Asset voulu mais dont une dépendance manque : pas installé, signalé, installé automatiquement dès que la dépendance est satisfaite. |
| **Dépendance (`depends`)** | Lien d'un asset vers d'autres (`modules`, `skills`, `rules`, `contexts`), avec des couches : `contexte ← module ← skill ← règle`. Une dépendance vers le haut est une erreur. |
| **`--cascade`** | Sémantique symétrique `enable`/`disable` : tire (ou retire) la fermeture des dépendances. Sans le flag, une dépendance manquante lève une erreur actionnable — on garde la main, car tirer un module a un coût. |
| **Prérequis (`requires`)** | Contrainte d'environnement d'un module (variables d'env, binaires, fichiers hôtes) : pas une dépendance entre assets. |

Référence : `agent/knowledge/business/assets-enfichables.md`,
`agent/knowledge/project/systeme-dependances.md`, [README](../README.md) § Règles / Modules / Skills / Dépendances.

---

## 3. Les profils de session

| Terme | Définition |
|---|---|
| **Profil de session** | Un **ensemble nommé d'assets** (modules, skills, règles, fragments de contexte) chargés **ensemble dans une session**, choisi par l'utilisateur en début de session selon le travail demandé. Un profil n'est pas un asset : c'est une graine, dont la charge est la fermeture de dépendances de ses assets. |
| **Catalogue `profiles.yaml`** | Définition des profils (description, `default`, `includes`). Disponibles par projet via un manifeste ; sans manifeste, tous le sont. |
| **Contexte de profil** | Ce qu'une session porte réellement : les textes des règles, skills et consignes des modules de la fermeture du profil — pas l'activation des assets au projet (un module inactif reste inactif). |
| **Question d'ouverture** | En début de session, le choix du profil (une seule fois). Une reprise de session conserve le profil actif ; seul un changement explicite la relance. |

Référence : `agent/knowledge/project/profils-session.md`, [README](../README.md) § Profils de session.

---

## 4. Le contexte projet

| Terme | Définition |
|---|---|
| **Contexte projet** | Les faits structurés du projet : URLs, dépôt GitLab/GitHub, intervenants, conventions, environnements. |
| **`project-context.yaml`** | Fichier de contexte, dans `agent/context/` de l'instance, saisi par l'utilisateur. Ne jamais y écrire de secret. |
| **`project-context.status`** | État validé par `boilersuit validate-context` : `complete`, `incomplete`, `absent`, `invalid`, plus les chemins manquants et les sections non validées. L'agent lit cet état, jamais il n'évalue le YAML lui-même. |
| **Fragments de schéma** | Le schéma de validation est découpé en fragments activables ; une section remplie mais non validée (fragment inactif) est tolérée et signalée. |

Référence : `agent/knowledge/project/contexte-projet.md`, [README](../README.md) § Contexte projet.

---

## 5. Le répertoire `agent/`

Savoirs et contexte du projet géré, consommés par les agents :

| Terme | Définition |
|---|---|
| **`agent/context/`** | Contexte de session : `project-context.yaml` et les sauvegardes de contexte par ticket. |
| **Knowledge** | La documentation durable du projet, dans `agent/knowledge/` : `business/` (notions métier, lisibles par tous) et `project/` (fonctionnel et technique, pour développeurs et agents). Mise à jour par le skill `maj-knowledge`. |
| **Sauvegarde de contexte** | Fichier `agent/context/<iid>.md` écrit par le skill `sauve-context` en fin de session, rattaché à un ticket, cumulatif d'une session à l'autre. |
| **Friction** | Un frottement de session (abstraction confuse, hypothèse fausse, test fragile, correction humaine…) capturé en fin de session, puis distillé en règle, test ou check quand il revient. |

Référence : `rules/repertoire-agent.md`, `rules/frictions.md`,
`agent/knowledge/` (les fichiers eux-mêmes).

---

## 6. Le travail git : lots, worktrees, fenêtres

| Terme | Définition |
|---|---|
| **Branche de travail** | Le clone git principal du projet et la branche extraite (souvent `main`) : ce que l'IDE ouvre, ce que la stack sert, ce sur quoi les tests s'exécutent. Elle **se déclare** (contexte projet) et se contrôle au démarrage de session. |
| **Lot de travail** | Ce qu'un worktree porte : une feature ou un ensemble de changements livrés ensemble. Le **push** clôt le lot — le commit seul ne suffit pas. |
| **Worktree de feature** | Copie git parallèle (`<projet>/.worktrees/<répertoire>`) où une session édite et committe son lot. Un worktree vit le temps de son lot ; le lot suivant en reçoit un nouveau. |
| **Verrou d'essai** | Fichier d'arbitrage (`.worktrees/.webtest.lock`) : un seul essai (test navigateur) à la fois, avec propriétaire, jeton et horodatage (péremption 30 min). |
| **Fenêtre de travail** | Période où le worktree est **rapatrié** dans la branche de travail, sous verrou : la branche de travail devient le lieu d'édition et de test (skills `ouvrir-fenetre` / `liberer-fenetre`). |
| **Libération** | Retour à l'état enregistré à l'ouverture (branche + SHA) après avoir remonté les fichiers non commités, puis relâché le verrou. |
| **Lot livré** | Worktree dont la branche a été pushée et qui est strictement propre : supprimable, balayé automatiquement aux moments d'action. |

Référence : [README](../README.md) § Worktrees et essais verrouillés,
`agent/knowledge/project/worktrees.md`, `modules/project-runner/rules/worktrees.md`.

---

## 7. La session de travail

| Terme | Définition |
|---|---|
| **Ticket** | Issue GitLab ou GitHub qui porte le travail. La session peut y être liée : le contexte sauvegardé se recharge alors au démarrage. Sans ticket, certaines sauvegardes sont inapplicables. |
| **Skills de session** | Le cycle de vie d'une session : `demarrer-session` (branche de travail), `ouvrir-fenetre` / `liberer-fenetre` (fenêtre de test), `consulter-etat` (lecture seule), `sauve-context` / `maj-knowledge` (sauvegardes), `fin-session` (clôture). |
| **Pilotage de session** | La règle de visibilité : pas de travail long en silence, pas de blocage caché, validation des commits, rapport de vérification en fin de tâche. |
| **Fenêtre vs worktree** | Ne pas confondre : le *worktree* est le répertoire parallèle du lot ; la *fenêtre* est le moment où ce contenu est rapatrié dans la branche de travail pour être visualisé ou testé. |

Référence : `rules/pilotage-session.md`, `rules/commits.md`, les `SKILL.md` de `skills/`.

---

## Pour aller plus loin

- **Référence technique** : [README.md](../README.md) (architecture, commandes, MCP, configuration).
- **Installation** : [INSTALL.md](../INSTALL.md) (prérequis, déploiement, dépannages).
- **Guides pratiques** : à venir dans `docs/guides/` (session de travail, gestion des assets, dépannage).
