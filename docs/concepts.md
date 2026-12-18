# Concepts et vocabulaire

> Première rédaction : 2026-11-24. Glossaire des notions
> d'opencode-boilersuit. Chaque entrée renvoie à la référence détaillée
> (README, `agent/knowledge/`).

## En bref

opencode-boilersuit habille chaque projet d'un **poste de travail OpenCode**
complet et isolé. Ce glossaire fixe le sens des mots du projet : le poste de
travail lui-même, les **assets enfichables** (ce qu'on branche sur un projet),
les **profils de session** (ce qu'on charge pour travailler), les **settings**
(les paramètres du projet), le répertoire **`agent/`**, et le vocabulaire
**git des lots de travail** (worktrees, fenêtres, verrou).

Deux publics lisent cette documentation — chaque section indique le sien :
**utilisateur** (piloter projets et sessions) ou **contributeur** (développer
l'outil ou y ajouter des éléments). Voir [index.md](index.md).

> **Ancien vocabulaire.** Le mot « contexte » désignait autrefois à la fois
> les paramètres du projet et le contexte de session. Les paramètres du
> projet s'appellent désormais **« settings »** (masculin invariable) ; si
> vous lisez « contexte projet » dans un document plus ancien, il s'agit des
> settings. Le mot « contexte » seul désigne maintenant le **contexte de
> session** uniquement.

---

## 1. Le poste de travail

*Public : utilisateur.*

| Terme | Définition |
|---|---|
| **Projet géré** | Projet source pour lequel opencode-boilersuit fournit un poste de travail. Son checkout est monté (en écriture) dans son conteneur. |
| **Instance** | Le poste de travail d'un projet : un conteneur Docker, un port HTTP, un répertoire `HOME` OpenCode dédié, ses MCP. Les instances fonctionnent simultanément, une par projet. |
| **Session** | Une conversation OpenCode dans une instance. Une session travaille sur **un projet, un sujet** (règle `perimetre-projet`). |
| **`boilersuit`** | La commande de référence du projet : gestion des projets, des assets, des profils, des worktrees, des settings. |
| **Source de contenu** | Racine dont les assets tirent leur provenance : `generique` (le dépôt lui-même, conventions universelles) et `entreprise/` (assets transverses à l'entreprise). Un nom d'asset est unique entre les sources. |

Référence : [README.md](../README.md) § Architecture, § Identification
des instances.

---

## 2. Les assets enfichables

*Public : utilisateur (usage), contributeur (création).*

Un **asset** est une fonctionnalité enfichable : on branche ce dont le projet
a besoin, rien de plus. Un asset **non activé n'existe pas** pour le projet.
Quatre familles :

| Famille | Définition | Exemples |
|---|---|---|
| **Module** | Un service et tout ce qui l'accompagne : outils MCP, consignes, installation (souvent un coût infrastructure — rebuild, restart). | `zereight/mcp-gitlab`, `github/github-mcp-server`, `boilersuit/project-runner`, `microsoft/playwright-mcp`, `florianbuetow/imap-mini-mcp` |
| **Skill** | Une procédure que l'agent suit à la demande. | `demarrer-session-developpement`, `ouvrir-fenetre`, `sauve-context`, `fin-session` |
| **Règle** | Une consigne permanente de travail, chargée dans le contexte de l'agent. | `commits`, `pilotage-session`, `style-doc` |
| **Fragment de settings** | Un bout du schéma de validation des settings du projet : il décrit une partie du `project-settings.yaml` (le dépôt GitLab, les branches, les personnes…) et n'est validé que s'il est activé. | `git-base`, `people`, `exchange-dir` |

Autres notions liées :

| Terme | Définition |
|---|---|
| **Socle** (`default: true`) | Asset installé d'office sur toute instance, activable ou non par projet. |
| **Activation** | `boilersuit asset enable\|disable <projet> <nom>` — décide ce qui est copié dans l'instance et listé dans son contexte. Un **manifeste** (`<config-dir>/rules.yaml`, `skills.yaml`, `modules.yaml`, `settings.yaml`) garde l'état voulu. |
| **État voulu / actif / installé** | *Voulu* : inscrit au manifeste. *Installé/actif* : le fichier présent dans l'instance fait foi (les assets personnels hors catalogue comptent comme actifs). |
| **« En attente »** | Asset voulu mais dont une dépendance manque : pas installé, signalé, installé automatiquement dès que la dépendance est satisfaite. |
| **Dépendance (`depends`)** | Lien d'un asset vers d'autres (`modules`, `skills`, `rules`, `settings`), avec des couches : `settings ← module ← skill ← règle`. Une dépendance vers le haut est une erreur. |
| **`--cascade`** | Sémantique symétrique `enable`/`disable` : tire (ou retire) la fermeture des dépendances. Sans le flag, une dépendance manquante lève une erreur actionnable — on garde la main, car tirer un module a un coût. |
| **Prérequis (`requires`)** | Contrainte d'environnement d'un module (variables d'env, binaires, fichiers hôtes) : pas une dépendance entre assets. |

Référence : `agent/knowledge/business/assets-enfichables.md`,
`agent/knowledge/project/systeme-dependances.md`, [README.md](../README.md)
§ Règles / Modules / Skills / Dépendances. Créer un asset :
[developpeur/README.md](developpeur/README.md).

---

## 3. Les profils de session

*Public : utilisateur.*

| Terme | Définition |
|---|---|
| **Profil de session** | Un **ensemble nommé d'assets** (modules, skills, règles, fragments de settings) chargés **ensemble dans une session**, choisi par l'utilisateur en début de session selon le travail demandé. Un profil n'est pas un asset : c'est une graine, dont la charge est la fermeture de dépendances de ses assets. |
| **Catalogue `profiles.yaml`** | Définition des profils (description, `default`, `includes`). Disponibles par projet via un manifeste ; sans manifeste, tous le sont. |
| **Contexte de profil** | Ce qu'une session porte réellement : les textes des règles, skills et consignes des modules de la fermeture du profil — pas l'activation des assets au projet (un module inactif reste inactif). |
| **Question d'ouverture** | En début de session, le choix du profil (une seule fois). Une reprise de session conserve le profil actif ; seul un changement explicite la relance. |

Référence : `agent/knowledge/project/profils-session.md`,
[README.md](../README.md) § Profils de session.

---

## 4. Les settings du projet

*Public : utilisateur.*

| Terme | Définition |
|---|---|
| **Settings du projet** | Les paramètres du projet : URLs, dépôt GitLab/GitHub, intervenants, conventions, environnements. (Ancien nom : « contexte projet ».) |
| **`project-settings.yaml`** | Fichier des settings, saisi par l'utilisateur dans l'instance (`opencode-home/<instance>/.config/opencode/project-settings.yaml` est la source de vérité ; `agent/settings/` en reçoit un miroir régénéré, jamais édité). Ne jamais y écrire de secret. |
| **`project-settings.status`** | État validé par `boilersuit validate-settings` : `complete`, `incomplete`, `absent`, `invalid`, plus les chemins manquants et les sections non validées. L'agent lit cet état, jamais il n'évalue le YAML lui-même. |
| **Fragments de schéma** | Le schéma de validation est découpé en fragments activables (catalogue `settings/`) ; une section remplie mais non validée (fragment inactif) est tolérée et signalée. |

Référence : `agent/knowledge/project/settings-projet.md`,
[README.md](../README.md) § Settings du projet.

---

## 5. Le répertoire `agent/`

*Public : contributeur (structure), utilisateur (ce qu'on y met).*

Savoirs et contexte du projet géré, consommés par les agents :

| Terme | Définition |
|---|---|
| **`agent/settings/`** | Miroir des settings du projet (`project-settings.yaml` + `.status`), régénéré à la synchro. |
| **`agent/context/`** | Contexte de session : les sauvegardes écrites par le skill `sauve-context`. |
| **Knowledge** | La documentation durable du projet, dans `agent/knowledge/` : `business/` (notions métier, lisibles par tous) et `project/` (fonctionnel et technique, pour développeurs et agents). Mise à jour par le skill `maj-knowledge`. |
| **Sauvegarde de contexte** | Fichier `agent/context/<iid>.md` écrit par le skill `sauve-context` en fin de session, rattaché à un ticket, cumulatif d'une session à l'autre. |
| **Friction** | Un frottement de session (abstraction confuse, hypothèse fausse, test fragile, correction humaine…) capturé en fin de session, puis distillé en règle, test ou check quand il revient. |

Référence : `rules/repertoire-agent.md`, `rules/frictions.md`,
`agent/knowledge/` (les fichiers eux-mêmes).

---

## 6. Le travail git : lots, worktrees, fenêtres

*Public : utilisateur.*

| Terme | Définition |
|---|---|
| **Branche de travail** | Le clone git principal du projet et la branche extraite (souvent `main`) : ce que l'IDE ouvre, ce que la stack sert, ce sur quoi les tests s'exécutent. Elle **se déclare** (settings du projet) et se contrôle au démarrage de session ; elle est la base des worktrees, pas un lieu de travail (sauf fenêtre ou exception déclarée). |
| **Provenance de branche** | Une branche nommée avec son origine : `main(local)` (clone de travail) ou `main(origin)` (dépôt distant). Jamais de nom nu — `main` seul est ambigu (règle `provenance-branches`). |
| **Lot de travail** | Ce qu'un worktree porte : une feature ou un ensemble de changements livrés ensemble. Le **push** clôt le lot — le commit seul ne suffit pas. |
| **Worktree de feature** | Copie git parallèle (`<projet>/.worktrees/<répertoire>`) où une session édite et committe son lot. Un worktree vit le temps de son lot ; le lot suivant en reçoit un nouveau. |
| **Verrou d'essai** | Fichier d'arbitrage (`.worktrees/.webtest.lock`) : un seul essai (test navigateur) à la fois, avec propriétaire, jeton et horodatage (péremption 30 min). |
| **Fenêtre de travail** | Période où le worktree est **rapatrié** dans la branche de travail, sous verrou : la branche de travail devient le lieu d'édition et de test (skills `ouvrir-fenetre` / `liberer-fenetre`). |
| **Libération** | Retour à l'état enregistré à l'ouverture (branche + SHA) après avoir remonté les fichiers non commités, puis relâché le verrou. |
| **Lot livré** | Worktree dont la branche a été pushée et qui est strictement propre : supprimable, balayé automatiquement aux moments d'action. |

Référence : [README.md](../README.md) § Worktrees et essais verrouillés,
`agent/knowledge/project/worktrees.md`,
`modules/boilersuit/project-runner/rules/worktrees.md`.

---

## 7. La session de travail

*Public : utilisateur.*

| Terme | Définition |
|---|---|
| **Ticket** | Issue GitLab ou GitHub qui porte le travail. La session peut y être liée : le contexte sauvegardé se recharge alors au démarrage. Sans ticket, certaines sauvegardes sont inapplicables. |
| **Skills de session** | Le cycle de vie d'une session : `demarrer-session-developpement` (branche de travail + worktree du lot), `ouvrir-fenetre` / `liberer-fenetre` (fenêtre de test), `consulter-etat` (lecture seule), `sauve-context` / `maj-knowledge` (sauvegardes), `fin-session` (clôture). |
| **Pilotage de session** | La règle de visibilité : pas de travail long en silence, pas de blocage caché, validation des commits, rapport de vérification en fin de tâche. |
| **Clôture de session** | Une session de développement ne se déclare pas terminée tant que sa production n'est pas réglée : commitée (règle `commits`), poussée quand `origin` existe, branche synchronisée, et le lot livré — mergé dans la branche de travail, ou différé sur décision de l'utilisateur — ou refus explicite (règle `cloture-session-developpement`). |
| **Fenêtre vs worktree** | Ne pas confondre : le *worktree* est le répertoire parallèle du lot ; la *fenêtre* est le moment où ce contenu est rapatrié dans la branche de travail pour être visualisé ou testé. |

Référence : `rules/pilotage-session.md`, `rules/commits.md`,
`rules/cloture-session-developpement.md`, les `SKILL.md`
de `skills/`. Guide : [utilisateur/session-de-travail.md](utilisateur/session-de-travail.md).

---

## Pour aller plus loin

- **Utiliser l'outil** : [utilisateur/](utilisateur/README.md) — guides
  pratiques (session de travail, gestion des assets, dépannage).
- **Contribuer** : [developpeur/](developpeur/README.md) — création
  d'assets, architecture de l'outillage.
- **Référence technique** : [README.md](../README.md) (architecture,
  commandes, MCP, configuration).
- **Installation** : [INSTALL.md](../INSTALL.md) (prérequis, déploiement,
  dépannages).
