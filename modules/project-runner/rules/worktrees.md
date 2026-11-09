# Worktrees et essais verrouillés

Chaque projet est travaillé en parallèle par plusieurs sessions via des
worktrees git : `<projet>/.worktrees/<répertoire>`. **Une session = un
worktree = une feature** (souvent liée à une issue GitLab) : toute session
qui modifie du code travaille dans son worktree. Le répertoire est déduit
de la branche (`/` → `-`) : branche `v2/1234-fix-login` → répertoire
`v2-1234-fix-login`. C'est le **nom du répertoire** qui est passé à
`webtest(activate, feature=…)`.

Règle simple, en permanence :

> **Tu as le verrou : ton code est dans la branche de travail.
> Tu n'as pas le verrou : tu travailles dans ton worktree.**

La branche de travail — le clone git principal du projet, appelée «
répertoire principal » dans les commandes webtest — reste libre et propre
pour les autres sessions. Seul le verrou d'essai autorise à y rapatrier le
code d'un worktree ; libérer le verrou, c'est remettre la branche de travail
dans son état initial.

Le worktree se crée dès qu'une session a du code à modifier, avec
`opencode-project worktree add` (côté hôte, option `--base <réf>` pour
choisir la branche de départ) ou `git worktree add` depuis cette session.
**Jamais depuis le conteneur `app`** (`project-runner.run`) : le `gitdir`
serait invalide côté hôte.

## Verrou d'essai (obligatoire)

Avec une stack applicative unique, la BDD et le web sont partagés : les
essais de features concurrentes se perturbent. Un verrou arbitre donc les
tests. Protocole, via le tool `project-runner.webtest` :

```
webtest(reserve, owner=ma-session)            → jeton (ou OCCUPÉ)
webtest(activate, feature=..., token=jeton)   → le code commité du worktree
                                                est reporté dans la branche de travail
tests web (playwright) / exécution du code modifié
webtest(restore, token=jeton)                 → retour à la branche/état initial
webtest(release, token=jeton)                 → libération
```

`webtest(status)` donne le détenteur du verrou, le worktree servi et le
mode d'activation du projet (`checkout` par défaut — le code commité est
reporté dans la branche de travail — ou `symlink` pour les docroots complets).

Règles :

- **Committez avant `activate`** : seul le code commité du worktree est
  reporté dans la branche de travail pendant la fenêtre de test. Le
  worktree reste le lieu d'édition/commit ; pendant la fenêtre, les tests
  (CLI, drush, web) s'exécutent depuis la racine du projet, le code de la
  feature y étant déjà.
- `activate` refuse si la branche de travail a des changements trackés
  non commités — committez ou stash-les d'abord.
- Si `OCCUPÉ par X` : attendre, ou s'arrêter en signalant explicitement
  que le verrou est détenu par un autre agent. Ne jamais voler un verrou
  actif (`force` n'est toléré que sur un verrou PÉRIMÉ, > 30 min).
- `restore` puis `release` sont systématiques en fin d'essai (fin de
  travail ou demande de l'utilisateur) : la branche de travail est rendue
  libre et propre pour les autres sessions.
- Conserver précieusement le jeton retourné par `reserve` : il est exigé
  par `activate`, `restore`, `release` et par les commandes verrouillées.

## Quelles commandes demandent le verrou ?

| Type d'exemple | Verrou |
|---|---|
| Lectures, inspection : `ls`, `cat`, `git status/diff/log`, édition de fichiers (dans son worktree) | jamais |
| **Exécution/compilation du code modifié** : tests, `drush`, lint, build, `composer`/`npm run`, migrations, Playwright, toute commande via le code activé | **obligatoire** |

Pour les commandes passées par `project-runner.run`, déclarer la
dépendance au code modifié : `run(command, project_dir, requires_lock=True,
token=jeton)`. Sans ce flag, le runner n'enforce pas — mais la règle ci-dessus
reste impérative. Les lectures et opérations git passent sans verrou
(`requires_lock=False`).

`project_dir` accepte la racine du projet ou un sous-chemin (typiquement
`<projet>/.worktrees/<feature>`) : la commande s'exécute depuis la racine,
dans le conteneur `app`. Pendant une fenêtre de test, le code de la feature
est déjà dans la branche de travail : lancez les commandes depuis la racine.

## Interdits

- Modifier du code dans la branche de travail hors fenêtre de verrou :
  sans verrou, le travail se fait dans son worktree.
- Modifier les fichiers de la stack Docker du projet (compose, Dockerfile,
  config nginx, templates) : la stack ne doit jamais être affectée.
- Créer ou supprimer un worktree **depuis le conteneur `app`** : le
  `gitdir` enregistré serait invalide côté hôte. Passer par
  `opencode-project worktree add|remove` ou par git depuis la session.
- `git worktree remove` / suppression de worktree d'un autre agent.
- `force` sur un verrou actif.
- Tester sans verrou (cf. tableau ci-dessus).
