# Instructions

Ce fichier est le noyau d'instructions commun à toutes les instances.
Les règles thématiques sont découpées, un thème par fichier, dans le
catalogue `rules/` à la racine du dépôt, **activables par projet** :

- `rules/repertoire-agent.md` — répertoire `agent/` du projet (settings, contextes de session, knowledge)
- `rules/settings-projet.md` — settings du projet (`project-settings.yaml`)
- `rules/choix-outils.md` — choix de l'outil / MCP (noyau)
- `rules/outils-inhabituels.md` — documentation des outils inhabituels (fiches d'usage)
- `rules/entretien-guides.md` — entretien des guides (mise à jour, élagage)
- `rules/commits.md` — validation des commits (découpage, contenu)
- `rules/provenance-branches.md` — provenance des branches (main(local), main(origin))
- `rules/style-doc.md` — style et lisibilité des contenus documentaires
- `rules/pourquoi.md` — documentation du pourquoi (commits, tests, incidents)
- `rules/frictions.md` — frictions de session : capturer, faire remonter, distiller
- `rules/pilotage-session.md` — pilotage de session (visibilité, validation, blocages)
- `rules/perimetre-projet.md` — périmètre de session (un projet, un sujet)
- `rules/delegation-sessions.md` — délégation de tâches : proposer la scission vers d'autres sessions interactives
- `rules/titre-session.md` — titre de session : marquer la fin de sujet
- `rules/cloture-session-developpement.md` — clôture de session de développement (production commitée, poussée, branche synchronisée)
- `rules/fichiers-echange.md` — fichiers d'échange et de travail (répertoire d'échange daté)

S'y ajoutent les règles des **modules activés** : chaque module
(`modules/<auteur>/<bibliotheque>/` à la racine du dépôt) porte ses propres règles
(ex. `modules/zereight/mcp-gitlab/rules/session-gitlab.md`,
`modules/boilersuit/project-runner/rules/worktrees.md`). Elles ne sont **plus**
assemblées ici : comme les règles de travail, elles sont chargées par
les **profils de session** (voir README « Profils de session ») — la
session ne porte que le contexte du profil choisi.

Règles, skills, modules et fragments proviennent de deux **sources** :
les catalogues à la racine du dépôt (source `generique`, conventions
utiles à n'importe qui) et `entreprise/` (source `entreprise`, assets
transverses à l'entreprise). Un nom d'asset est unique entre les
sources ; `asset list` indique la source de chacun.

Seules les règles marquées `bundle: true` (ouverture, conduite de
session) sont listées dans le champ `instructions` du `opencode.jsonc` :
c'est le seul contexte d'une session qui choisit « pas de profil ».

> **Note technique.** Les règles listées dans `instructions` sont
> chargées en session par OpenCode. Elles furent assemblées dans ce
> fichier, en fin de document, dans une région générée (`loaded-rules`),
> contournement de la régression upstream #51341 (champ accepté mais non
> consommé) : OpenCode les chargeant à nouveau, cette région est
> **retirée** par `boilersuit sync`, `asset generate` et
> `asset refresh-rules` — la double injection en payait le prix deux
> fois en contexte. Ne jamais la rétablir.

## Activation par instance

Une seule commande gère les quatre familles d'assets — règles, skills,
modules, fragments de settings : `boilersuit asset <action>
[--type <famille>]` (famille `all` par défaut).

Le noyau de règles s'active par projet : `boilersuit asset
enable|disable <projet> …` décide quelles règles sont copiées dans
l'instance (manifeste `rules.yaml`, état `(socle ∪ enabled) − disabled`).
Les modules s'activent de même (`--type module`), ce qui maintient à la
fois le bloc `mcp` et les entrées `instructions` des règles de modules.
Ces sections sont générées entre marqueurs : ne pas les éditer à la main.

Les chemins passent par `~/` (résolu depuis `$HOME`, propre à chaque
instance) : un chemin relatif serait résolu depuis le workspace du projet,
pas depuis le répertoire de configuration.

Les **skills** suivent le même principe : le catalogue vit dans `skills/`
(source `generique`) et `entreprise/skills/` (source `entreprise`), et
`boilersuit asset enable|disable` décide quels skills sont
copiés dans l'instance. Seuls les skills installés sont disponibles dans
la session.

Le **settings du projet** est modulaire lui aussi : son schéma de validation
est assemblé depuis des fragments (`settings/`, commandes
`boilersuit asset enable|disable`, manifeste `settings.yaml`).
Les assets déclarent les fragments qu'ils exploitent
(`depends.settings`) ; une section remplie d'un fragment inactif est
tolérée dans `project-settings.yaml` mais non validée, signalée dans
`project-settings.status`.

`boilersuit start|restart|sync` resynchronise `AGENTS.md` et les
règles actives depuis les catalogues, mais ne touche jamais au
`opencode.jsonc` local de l'instance (hors régions générées) ni à
`project-settings.yaml`.
