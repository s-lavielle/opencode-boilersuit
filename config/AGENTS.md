# Instructions

Ce fichier est le noyau d'instructions commun à toutes les instances.
Les règles thématiques sont découpées, un thème par fichier, dans le
répertoire `rules/` du répertoire de configuration (template versionné :
`config/rules/`) :

- `rules/repertoire-agent.md` — répertoire `agent/` du projet (contexte, knowledge)
- `rules/contexte-projet.md` — contexte projet (`project-context.yaml`)
- `rules/choix-outils.md` — choix de l'outil / MCP (noyau)
- `rules/commits.md` — approbation des commits
- `rules/style-doc.md` — style et lisibilité des contenus documentaires

S'y ajoutent les règles des **modules activés** : chaque module
(`modules/<nom>/` à la racine du dépôt) porte ses propres règles, chargées
en même temps que ses MCP (ex. `modules/gitlab/rules/session-gitlab.md`,
`modules/project-runner/rules/worktrees.md`).

Ces fichiers sont chargés en complément de ce noyau par le champ
`instructions` du `opencode.jsonc` de l'instance. Chaque projet n'active
que les règles qui le concernent : **seules les règles chargées
s'appliquent**.

## Activation par instance

Le template `config/opencode.jsonc` liste les règles du noyau. La copie
locale de chaque instance
(`opencode-home/<id>/.config/opencode/opencode.jsonc`) est propre au
projet : les modules s'y activent avec `opencode-project module
enable|disable`, qui maintient à la fois le bloc `mcp` et les entrées
`instructions` des règles de modules. Ces deux sections sont générées
entre marqueurs : ne pas les éditer à la main.

Les chemins passent par `~/` (résolu depuis `$HOME`, propre à chaque
instance) : un chemin relatif serait résolu depuis le workspace du projet,
pas depuis le répertoire de configuration.

Les **skills** suivent le même principe : le catalogue vit dans `skills/`
à la racine du dépôt, et `opencode-project skill enable|disable` décide
quels skills sont copiés dans l'instance. Seuls les skills installés sont
disponibles dans la session.

`opencode-project start|restart|sync` resynchronise `AGENTS.md` et `rules/`
depuis le template, mais ne touche jamais au `opencode.jsonc` local de
l'instance ni à `project-context.yaml`.
