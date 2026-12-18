# Worktrees, branche de travail et fenêtres de verrou

Chaque projet est travaillé en parallèle par plusieurs sessions via des
worktrees git : `<projet>/.worktrees/<répertoire>`. **Un worktree = un lot
de travail** (souvent une feature liée à une issue GitLab) : toute session
qui modifie du code travaille dans un worktree, et **enchaîne les
worktrees au fil de ses lots** — un nouveau lot démarre dans un nouveau
worktree. Le répertoire est déduit de la branche (`/` → `-`) : branche
`v2/1234-fix-login` → répertoire `v2-1234-fix-login`. C'est le **nom du
répertoire** qui est passé à `webtest(activate, feature=…)`.

Cette page porte la **conduite** — ce qui gouverne chaque session. Le
**modèle détaillé** (trois états au complet, cycle de vie du worktree,
déclaration de la branche de travail, transition d'outillage) vit dans le
skill **`worktrees-modele`**, chargé à l'invocation avec l'outil `skill`.

## Vocabulaire

- **Branche de travail** : le clone git principal du projet (`<projet>`) et
  la branche qui y est extraite — ce que l'IDE ouvre, ce que la stack sert.
  Les commandes webtest l'appellent « répertoire principal ». Elle est
  **déclarée, jamais déduite** (skill `worktrees-modele`).
- **Lot de travail** : ce qu'un worktree porte — une feature ou un
  ensemble de changements livrés ensemble (une branche, un push). Un
  worktree vit le temps de son lot.
- **Worktree de feature** : `<projet>/.worktrees/<répertoire>`, copie git
  parallèle où une session édite et committe son lot.
- **Fenêtre** : période où un worktree est rapatrié dans la branche de
  travail, sous verrou.
- **Verrou d'essai** : `<projet>/.worktrees/.webtest.lock` — un seul
  utilisateur de la branche de travail à la fois.

Branche nommée, provenance nommée : `main(local)`, `main(origin)` —
jamais de nom nu (règle `provenance-branches`).

« Rapatrier le worktree dans la branche de travail » décrit l'opération ;
d'autres formulations (« récupérer », « remonter »…) renvoient à la même
intention. Le vocabulaire est souple : en cas de doute sur le sens d'une
demande, demander confirmation avant d'agir.

## Modèle : trois états

1. **Worktree libre** — chacun travaille dans son worktree ; la branche de
   travail reste libre et propre pour les autres sessions.
2. **Fenêtre (sous verrou)** — le contenu du worktree (commits et fichiers
   modifiés) descend dans la branche de travail : **échange de places**,
   la branche de la feature s'y trouve extraite et le worktree physique
   est supprimé (une branche n'est extraite qu'à un seul endroit). La
   branche de travail devient le lieu de travail.
3. **Libération** — les fichiers non commités remontent dans un worktree
   recréé sur la branche de la feature, puis la branche de travail reprend
   **l'état enregistré à l'ouverture de la fenêtre** (branche + SHA).

Le détail de chaque état est dans le skill `worktrees-modele`.

Règle simple, en permanence :

> **Tu as le verrou : ton code est dans la branche de travail.
> Tu n'as pas le verrou : tu travailles dans ton worktree.**

## Lieu de travail par défaut

Le lieu de travail par défaut de la session est **le worktree créé pour
son lot** (`worktree add` branché sur la branche de travail). La branche
de travail (typiquement `main`) est la base des worktrees et l'état
restauré à la libération — **pas un lieu de travail**.

Les exceptions — travailler dans la branche de travail hors fenêtre — se
déclarent à l'utilisateur, motivées, à chacune :

- **Livraison** — merge du lot dans la branche de travail (non couvert
  par le verrou) ; le push de la branche clôt le lot (règle
  `cloture-session-developpement`) ;
- **Demande explicite de l'utilisateur** — ex. hotfix direct : l'agent la
  consigne dans le compte rendu.

L'agent ne propose jamais spontanément une exception : sa proposition
par défaut est toujours le worktree. Une exception hors d'un parcours
demandé par l'utilisateur n'est pas exécutée sans son accord.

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

Pour les commandes passées par `boilersuit/project-runner.run`, déclarer la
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

- Travailler dans la branche de travail hors fenêtre de verrou ou hors
  exception déclarée (livraison, demande explicite de l'utilisateur) :
  sans verrou, le travail se fait dans son worktree.
- Modifier les fichiers de la stack Docker du projet (compose, Dockerfile,
  config nginx, templates) : la stack ne doit jamais être affectée.
- Créer ou supprimer un worktree **depuis le conteneur `app`** : le
  `gitdir` serait invalide côté hôte. Passer par
  `boilersuit worktree add|remove` ou par git depuis la session.
- Supprimer le worktree d'un autre agent.
- `force` sur un verrou actif.
