# host-runner — commandes hôtes pré-déclarées

L'agent n'exécute **jamais** de commande libre sur l'hôte. Il n'invoque que
des **alias nommés** via `host_run`, avec des valeurs de paramètres
validées. Toute autre tentative est refusée.

## Outils

- `host_list(project_dir)` — les alias disponibles pour le projet (socle
  `boilersuit.*` + commandes déclarées du projet), avec leurs paramètres
  autorisés. Consulter cette liste avant toute commande.
- `host_run(name, project_dir, params, token)` — exécute un alias. `params`
  ne contient que les valeurs des paramètres déclarés : toute valeur hors
  énumération ou hors format est refusée **avant** exécution.

## Règles d'usage

- Ne jamais tenter de ligne de commande libre, ni de valeurs contenant des
  métacaractères shell (`;`, `|`, `$()`…) : l'exécution se fait sans shell
  et ces valeurs seraient de toute façon refusées ou passées telles quelles
  comme un argument unique.
- Les alias `boilersuit.*` couvrent la lecture (`worktree list|status`,
  `asset list|info`, `validate-context`, `list`) et la gestion des
  worktrees (`worktree add|remove|close|prune`, actions à jeton
  `reserve|activate|restore|release|force`). Les commandes **relais** —
  livraison (`git.push`, voir ci-dessous), ouverture d'URL (`web.open`) et
  celles que l'utilisateur ajoute — sont déclarées en YAML (socle
  `host-runner/commands/`, projet `host-commands.d/`) et peuvent être
  retirées ou redéfinies par le projet : s'en tenir à `host_list` pour
  l'état du jour. Les commandes de vie de l'instance (`start`, `restart`,
  `sync`, `asset enable|disable`…) ne sont pas exposées : ce sont des
  actions humaines.
- **Livrer une branche** : `host_run("boilersuit.git.push", {branche:
  …})` (paramètre `remote` optionnel, défaut `origin`). La branche est
  toujours explicite — jamais de push nu, qui pousserait la branche de
  travail de la racine et non celle du lot. Le push s'exécute sur l'hôte,
  avec l'identité SSH de l'utilisateur. Un alias `git-push` maison n'est
  pas nécessaire : le socle porte `boilersuit.git.push` (un projet peut
  le retirer ou le redéfinir dans `host-commands.d/`, sur décision de
  l'humain). Un refus « jeton de relais refusé » n'appelle **aucun jeton
  à fournir** (pas de paramètre `token` à déclarer) : c'est le relais
  hôte qu'il faut remettre en service — redémarrage depuis l'hôte
  (`boilersuit start`), action humaine.
- Un alias `requires_lock` exige le jeton du verrou de test : réservez via
  `boilersuit/project-runner.webtest(reserve)`, passez `token=...`, puis `restore` et
  `release` en fin de test (voir les règles worktrees de project-runner).
- Les fichiers de commandes du projet (`host-commands.yaml`,
  `host-commands.d/*.yaml`) et du socle (`host-runner/commands/`) sont
  édités par l'humain : **ne jamais les modifier soi-même**, ni ajouter ni
  retirer une commande de sa propre initiative. Leur validation est
  `boilersuit hostcheck <projet>`.
- En cas de refus, corriger les paramètres fournis — jamais contourner :
  un alias absent des sources ne devient pas exécutable par un autre moyen.
- Pour les commandes **dans le conteneur applicatif**, utiliser
  `boilersuit/project-runner.run` comme d'habitude : `host_run` ne sert qu'à l'hôte.

Chaque exécution est journalisée (alias, paramètres, code de sortie) dans
le journal de l'instance (`opencode-home/<instance>/host-runner.log`).
