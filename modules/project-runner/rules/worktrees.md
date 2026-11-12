# Worktrees, branche de travail et fenêtres de verrou

Chaque projet est travaillé en parallèle par plusieurs sessions via des
worktrees git : `<projet>/.worktrees/<répertoire>`. **Un worktree = un lot
de travail** (souvent une feature liée à une issue GitLab) : toute session
qui modifie du code travaille dans un worktree, et **enchaîne les
worktrees au fil de ses lots** — un nouveau lot démarre dans un nouveau
worktree. Le répertoire est déduit de la branche (`/` → `-`) : branche
`v2/1234-fix-login` → répertoire `v2-1234-fix-login`. C'est le **nom du
répertoire** qui est passé à `webtest(activate, feature=…)`.

## Vocabulaire

- **Branche de travail** : le clone git principal du projet (`<projet>`) et
  la branche qui y est extraite — ce que l'IDE ouvre, ce que la stack sert.
  Les commandes webtest l'appellent « répertoire principal ». Elle est
  **déclarée, jamais déduite** (voir plus bas).
- **Lot de travail** : ce qu'un worktree porte — une feature ou un
  ensemble de changements livrés ensemble (une branche, un push). Un
  worktree vit le temps de son lot.
- **Worktree de feature** : `<projet>/.worktrees/<répertoire>`, copie git
  parallèle où une session édite et committe son lot.
- **Fenêtre** : période où un worktree est rapatrié dans la branche de
  travail, sous verrou.
- **Verrou d'essai** : `<projet>/.worktrees/.webtest.lock` — un seul
  utilisateur de la branche de travail à la fois.

« Rapatrier le worktree dans la branche de travail » décrit l'opération ;
d'autres formulations (« récupérer », « remonter »…) renvoient à la même
intention. Le vocabulaire est souple : en cas de doute sur le sens d'une
demande, demander confirmation avant d'agir.

## Modèle : trois états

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

Règle simple, en permanence :

> **Tu as le verrou : ton code est dans la branche de travail.
> Tu n'as pas le verrou : tu travailles dans ton worktree.**

## Cycle de vie du worktree

Un worktree naît pour un lot et ne lui survit pas :

1. **Création** — `worktree add` (côté hôte) pour un nouveau lot, branché
   sur la branche de travail.
2. **Travail** — édition et commits dans le worktree, fenêtres de verrou
   au besoin (modèle ci-dessus).
3. **Livraison** — le **push de la branche** clôt le lot. Le commit seul
   ne suffit pas : WIP, fixup, amend et retours de revue ne sont pas des
   fins de travail. Le push, lui, marque le travail enregistré upstream,
   donc récupérable sans le worktree.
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
seule). Le MCP `project-runner.webtest` ne balaye pas : `worktree prune`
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

- **Déclaration** — `project-context.yaml` porte la branche de travail
  usuelle (`conventions.default_branch`) et les branches principales avec
  leur contexte d'utilisation (`conventions.main_branches` : un nom et un
  descriptif par branche).
- **Au démarrage de session** :
  1. vérifier que la branche de travail est **propre** (aucune
     modification) ;
  2. sinon, signaler que la branche de travail actuelle n'est pas propre
     et qu'elle doit l'être, puis proposer de nettoyer (stash / commit /
     abandon des modifications) ;
  3. proposer le choix de la branche de travail :
     - la branche courante (proposée uniquement si elle est propre) ;
     - les branches principales du dépôt (liste déclarée dans le contexte,
       complétée par les branches récentes détectées), avec leur
       descriptif ;
     - un champ libre pour repartir d'un tag ou d'un commit précis.
- **Confirmation** — au premier moment qui engage (réserve du verrou,
  rapatriement, première modification de code), confirmer la branche
  retenue (branche + SHA + propreté) avant de continuer.
- Un tag ou un commit comme branche de travail sert de base aux worktrees
  (`worktree add --base <ref>`) ; la libération y retourne en HEAD détaché.
- **Changer de branche de travail en cours de session = fermer la fenêtre
  et en rouvrir une autre** : la restauration doit rester non ambiguë.

## Verrou : protocole

```text
reserve → rapatriement → travail, commits, tests → libération
```

- Un seul utilisateur de la branche de travail à la fois (BDD et web
  partagés) : les autres worktrees attendent, ou s'arrêtent en signalant
  que le verrou est détenu par un autre agent.
- Le verrou est pris à l'ouverture de la fenêtre et tenu jusqu'à la
  libération ; il mémorise la branche/SHA d'origine, restaurés à la fin.
- Ne jamais voler un verrou actif : `force` n'est toléré que sur un verrou
  PÉRIMÉ (> 30 min).
- Conserver précieusement le jeton retourné par `reserve` : il est exigé
  par toutes les commandes verrouillées.

## Quelles commandes demandent le verrou ?

| Type d'exemple | Verrou |
|---|---|
| Lectures, inspection : `ls`, `cat`, `git status/diff/log`, édition de fichiers (dans son worktree) | jamais |
| **Tout travail dans la branche de travail** : édition, tests, `drush`, lint, build, `composer`/`npm run`, migrations, Playwright, navigateur | **obligatoire** |

Pour les commandes passées par `project-runner.run`, déclarer la
dépendance au code modifié : `run(command, project_dir, requires_lock=True,
token=jeton)`. Sans ce flag, le runner n'enforce pas — mais la règle
ci-dessus reste impérative. Les lectures et opérations git passent sans
verrou (`requires_lock=False`).

`project_dir` accepte la racine du projet ou un sous-chemin
(`<projet>/.worktrees/<feature>`) : la commande s'exécute depuis la
racine, dans le conteneur `app`. Pendant une fenêtre, le code de la
feature est déjà dans la branche de travail : lancez les commandes depuis
la racine.

## Interdits

- Travailler dans la branche de travail hors fenêtre de verrou : sans
  verrou, le travail se fait dans son worktree.
- Modifier les fichiers de la stack Docker du projet (compose, Dockerfile,
  config nginx, templates) : la stack ne doit jamais être affectée.
- Créer ou supprimer un worktree **depuis le conteneur `app`** : le
  `gitdir` serait invalide côté hôte. Passer par
  `opencode-project-py worktree add|remove` ou par git depuis la session.
- Supprimer le worktree d'un autre agent.
- `force` sur un verrou actif.

## Transition (outillage actuel)

`webtest` (`opencode-project-py worktree reserve|activate|restore|release`)
implémente aujourd'hui une variante plus restrictive du modèle : `activate`
ne rapporte que le **code commité** du worktree (committez avant) et laisse
le worktree en place ; `restore` revient à la branche/SHA enregistrés ;
`release` libère. Le rapatriement complet — le swap décrit plus haut, avec
les fichiers non commités et la suppression/recréation du worktree — est
l'évolution cible, pas encore outillée. La suppression des lots livrés,
elle, est outillée (« Cycle de vie du worktree » ci-dessus). En
attendant :

- visualiser ou tester du code commité : `reserve` → `activate` → tests →
  `restore` → `release` ;
- rapatrier des fichiers non commités : le faire explicitement (ex. `git
  diff` depuis le worktree, appliqué dans la branche de travail) **sous
  verrou**, et restituer l'état à la libération.
