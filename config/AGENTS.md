# Instructions

Ce fichier est le noyau d'instructions commun à toutes les instances.
Les règles thématiques sont découpées, un thème par fichier, dans le
répertoire `rules/` du répertoire de configuration (template versionné :
`config/rules/`) :

- `rules/repertoire-agent.md` — répertoire `agent/` du projet (contexte, knowledge)
- `rules/contexte-projet.md` — contexte projet (`project-context.yaml`)
- `rules/session-gitlab.md` — ouverture de session et ticket GitLab
- `rules/choix-outils.md` — choix de l'outil / MCP
- `rules/worktrees.md` — worktrees et essais verrouillés (verrou de test)
- `rules/commits.md` — approbation des commits
- `rules/style-doc.md` — style et lisibilité des contenus documentaires

Ces fichiers sont chargés en complément de ce noyau par le champ
`instructions` du `opencode.jsonc` de l'instance. Chaque projet n'active
que les règles qui le concernent : **seules les règles chargées
s'appliquent**.

## Activation par instance

Le template `config/opencode.jsonc` liste toutes les règles. La copie
locale de chaque instance
(`opencode-home/<id>/.config/opencode/opencode.jsonc`) est propre au
projet : on y retire (ou on y ajoute) les entrées `instructions`
correspondant aux règles applicables.

Les chemins passent par `~/` (résolu depuis `$HOME`, propre à chaque
instance) : un chemin relatif serait résolu depuis le workspace du projet,
pas depuis le répertoire de configuration.

`opencode-project start|restart|sync` resynchronise `AGENTS.md` et
`rules/` depuis le template, mais ne touche jamais au `opencode.jsonc`
local de l'instance ni à `project-context.yaml`.
