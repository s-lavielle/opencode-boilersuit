---
name: worktrees-modele
description: Référence du modèle de worktrees — cycle de vie d'un worktree (création, livraison, suppression des lots livrés, garde-fous), déclaration et contrôle de la branche de travail, transition d'outillage (webtest : reserve/activate/restore/release). À charger pour les manœuvres : créer, fermer ou nettoyer des worktrees, livrer un lot, choisir ou changer de branche de travail.
---

# Modèle de worktrees — référence

Conduite quotidienne (règle d'or, verrou, interdits) :
`modules/boilersuit/project-runner/rules/worktrees.md`. Cette référence détaille le
modèle pour les **manœuvres** : cycle de vie des worktrees, branche de
travail, outillage.

## Modèle : trois états (détail)

1. **Worktree libre** — chacun travaille dans son worktree ; la branche de
   travail reste libre et propre pour les autres sessions.
2. **Fenêtre (sous verrou)** — le rapatriement est un **échange de
   places** : le contenu du worktree (commits et fichiers modifiés) descend
   dans la branche de travail, la branche de la feature s'y trouve extraite
   et le worktree physique est supprimé (une branche n'est extraite qu'à un
   seul endroit). La branche de travail devient le lieu de travail :
   édition, commits sur la branche de la feature, tests navigateur,
   visibilité IDE. Les autres worktrees attendent la libération.
3. **Libération** — les fichiers non commités remontent dans un worktree
   recréé sur la branche de la feature, puis la branche de travail reprend
   **l'état enregistré à l'ouverture de la fenêtre** (branche + SHA) :
   libre et propre pour les autres sessions.

## Cycle de vie du worktree

Un worktree naît pour un lot et ne lui survit pas :

1. **Création** — `worktree add` (côté hôte) pour un nouveau lot, branché
   sur la branche de travail. C'est le premier acte après la déclaration
   de la branche de travail (skill `demarrer-session-developpement`) : le lot démarre
   dans son worktree, pas dans la branche de travail. Les repères git du
   volet (section `git`, règle `info-session`) suivent le mouvement :
   `worktree` et `branche-cible` mis à jour à chaque nouveau lot.
2. **Travail** — édition et commits dans le worktree, fenêtres de verrou
   au besoin (modèle trois états, règle `worktrees.md`). L'état du lot
   (`git.etat` du volet) suit : `En cours` au travail, `local` au commit.
3. **Livraison** — le **push de la branche** clôt le lot. Le commit seul
   ne suffit pas : WIP, fixup, amend et retours de revue ne sont pas des
   fins de travail. Le push, lui, marque le travail enregistré upstream,
   donc récupérable sans le worktree. `git.etat` passe à `distant`, puis
   `MR créée` à l'ouverture d'une revue (sa référence dans `git.mr` ou
   `git.pr`) et `mergé` au merge.
4. **Suppression automatique** — dès que le worktree est **strictement
   propre** (aucune modification, ni fichier non tracké, ni fichier
   ignoré). `vendor`, `core`, `settings`, `.env`… comptent comme des
   empêchements : s'il en reste, la suppression automatique est
   **refusée**, et le nettoyage reste manuel (`worktree remove`, avec
   confirmation).
5. **Lot suivant** — les changements suivants démarrent dans un nouveau
   worktree (une branche n'est extraite qu'à un seul endroit).

**Outillage** (balayage opportuniste) : git n'a pas de hook post-push —
la suppression a lieu au prochain moment d'action, via `worktree close
<repo> <nom>`, `worktree prune <repo>`, et automatiquement après
`worktree add` et `worktree release`. `worktree list` et `worktree
status` **signalent** les lots livrés sans rien supprimer (lecture
seule). Le MCP `boilersuit/project-runner.webtest` ne balaye pas : `worktree prune`
ou le prochain `worktree add` comblent.

Garde-fous :

- jamais de suppression automatique pendant une fenêtre ou avec un verrou
  tenu sur le worktree ;
- jamais depuis le conteneur `app` (`gitdir` invalide côté hôte), ni sur le
  worktree d'un autre agent ;
- la suppression emporte le répertoire de travail de la session : la
  session doit être déplacée (branche de travail ou worktree suivant),
  jamais laissée dans un répertoire supprimé ;
- à la libération d'une fenêtre : si la branche est déjà poussée et que le
  worktree recréé serait strictement propre, ne pas le recréer — le lot
  est déjà livré.

## Branche de travail : déclaration et contrôle

La branche de travail ne se devine pas : elle se déclare.

- **Déclaration** — `project-settings.yaml` porte la branche de travail
  usuelle (`conventions.default_branch`) et les branches principales avec
  leur contexte d'utilisation (`conventions.main_branches` : un nom et un
  descriptif par branche).
- **Provenance** — une branche nommée l'est avec sa provenance
  (`main(local)`, `main(origin)`, règle `provenance-branches`) : la
  déclaration dit laquelle est visée, et l'écart local/distant se
  vérifie avant de servir de base.
- **Au démarrage de session** :
  1. vérifier que la branche de travail est **propre** (aucune
     modification) ;
  2. sinon, signaler que la branche de travail actuelle n'est pas propre
     et qu'elle doit l'être, puis proposer de nettoyer (stash / commit /
     abandon des modifications) et de rechercher les sessions ayant
     produit les fichiers concernés (leur provenance éclaire le choix,
     voir `demarrer-session-developpement`) ;
  3. proposer le choix de la branche de travail :
     - la branche courante (proposée uniquement si elle est propre) ;
     - les branches principales du dépôt (liste déclarée dans les settings,
       complétée par les branches récentes détectées), avec leur
       descriptif ;
     - un champ libre pour repartir d'un tag ou d'un commit précis.
- **Confirmation** — au premier moment qui engage (réserve du verrou,
  rapatriement, première modification de code), confirmer la branche
  retenue (branche + provenance + SHA + propreté) avant de continuer.
- **Lieu de travail** — la branche de travail est la base des worktrees,
  pas un lieu de travail : le travail de la session se fait dans le
  worktree créé pour le lot. Les exceptions (travail dans la branche de
  travail hors fenêtre) se déclarent, motivées : livraison (merge du
  lot, non couvert par le verrou) et demande explicite de l'utilisateur
  (règle `worktrees.md`).
- Un tag ou un commit comme branche de travail sert de base aux worktrees
  (`worktree add --base <ref>`) ; la libération y retourne en HEAD détaché.
- **Changer de branche de travail en cours de session = fermer la fenêtre
  et en rouvrir une autre** : la restauration doit rester non ambiguë.

## Transition (outillage actuel)

`webtest` (`boilersuit worktree reserve|activate|restore|release`)
implémente aujourd'hui une variante plus restrictive du modèle : `activate`
ne rapporte que le **code commité** du worktree (committez avant) et laisse
le worktree en place ; `restore` revient à la branche/SHA enregistrés ;
`release` libère. Le rapatriement complet — le swap décrit dans la règle
`worktrees.md`, avec les fichiers non commités et la suppression/recréation
du worktree — est l'évolution cible, pas encore outillée. La suppression
des lots livrés, elle, est outillée (« Cycle de vie du worktree »
ci-dessus). En attendant :

- visualiser ou tester du code commité : `reserve` → `activate` → tests →
  `restore` → `release` ;
- rapatrier des fichiers non commités : le faire explicitement (ex. `git
  diff` depuis le worktree, appliqué dans la branche de travail) **sous
  verrou**, et restituer l'état à la libération.
