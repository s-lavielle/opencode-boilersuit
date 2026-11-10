# Instructions

Ce fichier est le noyau d'instructions commun à toutes les instances.
Les règles thématiques sont découpées, un thème par fichier, dans le
répertoire `rules/` du répertoire de configuration (template versionné :
`config/rules/`) :

- `rules/repertoire-agent.md` — répertoire `agent/` du projet (contexte, knowledge)
- `rules/contexte-projet.md` — contexte projet (`project-context.yaml`)
- `rules/choix-outils.md` — choix de l'outil / MCP (noyau)
- `rules/outils-inhabituels.md` — documentation des outils inhabituels (fiches d'usage)
- `rules/entretien-guides.md` — entretien des guides (mise à jour, élagage)
- `rules/commits.md` — validation des commits (découpage, contenu)
- `rules/style-doc.md` — style et lisibilité des contenus documentaires
- `rules/pourquoi.md` — documentation du pourquoi (commits, tests, incidents)
- `rules/frictions.md` — frictions de session : capturer, faire remonter, distiller
- `rules/pilotage-session.md` — pilotage de session (visibilité, validation, blocages)
- `rules/perimetre-projet.md` — périmètre de session (un projet, un sujet)
- `rules/fichiers-echange.md` — fichiers d'échange et de travail (répertoire `tmp/`)

S'y ajoutent les règles des **modules activés** : chaque module
(`modules/<nom>/` à la racine du dépôt) porte ses propres règles, chargées
en même temps que ses MCP (ex. `modules/gitlab/rules/session-gitlab.md`,
`modules/project-runner/rules/worktrees.md`).

Ces fichiers sont listés dans le champ `instructions` du `opencode.jsonc`
de l'instance. Chaque projet n'active que les règles qui le concernent :
**seules les règles listées s'appliquent**.

> **Note technique.** OpenCode v2 accepte le champ `instructions` mais n'en
> charge pas les entrées en session (issue upstream #51341). Les règles
> listées sont donc **assemblées dans ce fichier**, en fin de document,
> dans une région générée (`loaded-rules`) par `opencode-project sync`,
> `module generate` et `module refresh-rules`. Le champ `instructions`
> reste la liste de référence. Quand OpenCode chargera à nouveau
> `instructions` (montée de version au-delà de la correction upstream),
> supprimer la région générée : les règles se rechargeront via
> `instructions`, sans double injection.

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
