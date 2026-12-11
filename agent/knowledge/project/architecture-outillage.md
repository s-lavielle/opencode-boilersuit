# Architecture de l'outillage (`tools/`)

> Première rédaction : 2026-11-12. Mise à jour : 2026-11-19 — commande
> renommée `boilersuit`, script bash supprimé. Mise à jour : 2026-11-20 —
> tests sautés silencieusement sans `jsonschema`. Mise à jour :
> 2026-11-23 — rendu des tableaux à replis maîtrisés. Mise à jour :
> 2026-11-24 — cadrage nominal/historique des modes (décision).

## En bref

La commande de référence est **`./boilersuit`** (Python,
`tools/`, ex-`opencode-project-py`) ; l'ancien script bash
`./opencode-project`, déprécié, a été **supprimé** (il partageait les
mêmes fichiers d'état). Le code Python est découpé en paquets par
domaine ; les familles
d'assets (règles, skills, modules, fragments) partagent un moteur
commun (`assets/`) et s'empilent dans un sens unique d'import, les
imports croisés vers le haut étant **différés** pour éviter les cycles. Le code s'exécute dans l'image d'outillage
(mode **nominal**, `container`, full container) ou, en mode historique à
éviter, sur l'hôte (`host`) — voir « Deux modes d'exécution » plus bas.

## En détail

### Carte des paquets

| Paquet | Rôle |
|---|---|
| `common/` | noyau partagé (console, chemins, sources de catalogue, git, erreurs, rendu des tableaux, choix du runtime) |
| `instance/` | identité d'instance (hash du chemin), `.env.d/`, ports, HOME, migration des settings (anciens noms, état mixte) |
| `compose/` | unique frontière Docker (stacks projet + image d'outillage) |
| `runner/` | runners MCP — project-runner (conteneur applicatif) et host-runner (alias hôtes) : backends hôte et container, diagnostics |
| `worktrees/` | worktrees, lots de travail et verrou d'essai (voir `knowledge/project/worktrees.md`) |
| `deps/` | système de dépendances (graph, plan, apply) |
| `assets/` | moteur commun des assets : catalogue multi-sources, manifestes, synchro, commande unique `asset` |
| `rule_config/`, `skill_config/`, `settings_config/` | adaptateurs des familles règle, skill, fragment (spécificités de copie et de génération) |
| `module_config/` | adaptateur du module + mécanique du opencode.jsonc (`jsonc`, `regions`, `agents_md`) |
| `plugin_config/` | plugins cœur (`plugins/` du dépôt) : installation sur toute instance, entrées du tableau `plugins` (région écrite par `module_config`) |
| `project_settings/` | settings du projet : catalogue de fragments, validation JSON Schema, parseur YAML minimal (séquences en ligne supportées) |
| `profile_config/` | profils de session (catalogue `profiles.yaml`, manifeste, commande `profile`) — ensembles d'assets, hors du modèle d'assets (voir `knowledge/project/profils-session.md`) |
| `metrics/` | métriques de session : lecture seule de la base OpenCode, instantanés JSONL et indicateurs dérivés (voir `knowledge/project/metriques-session.md`) |
| `cli/` | commandes Python (`boilersuit`) |

L'ancien script bash déprécié appelle le shim `tools/asset_config.py`
(moteur `assets/`) ; `tools/profile_config.py` est le shim équivalent
des profils, non encore appelé par le bash. Les tests vivent dans
`tools/tests/` (`python3 -m unittest discover -s tools -p 'test_*.py'`),
sans dépendance externe hormis `jsonschema` (validation des settings du projet).
**Sans `jsonschema` sur l'hôte, les tests `RealSchemaTest` sont sautés
silencieusement** — la suite passe au vert sans les avoir exécutés :
vérifier le décompte des sautés, ou rejouer la suite dans l'image
d'outillage (constaté 2026-11-20). Rejeu possible depuis le conteneur
OpenCode (sans pip ni `ensurepip` ; la venv `project-runner/.venv` est
cp313, incompatible avec son python3.11) : télécharger `pip.pyz`
(`bootstrap.pypa.io/pip/pip.pyz`), `python3 pip.pyz install --target
/tmp/pylibs 'jsonschema[format]'`, puis `PYTHONPATH=/tmp/pylibs python3
-m unittest discover -s tools -p 'test_*.py'` — `STRICT_TESTS=1` refuse
les sauts restants (constaté 2026-12-01).

### Catalogues multi-sources

Les quatre familles se chargent depuis **plusieurs racines**
(« sources ») : `generique` (le dépôt lui-même) et `entreprise/`
(couche entreprise). `common/sources.py` normalise des paires
`(id, répertoire)` (valeurs CLI `id=chemin` répétables, un chemin nu
rattaché à `generique` pour l'interface historique) ; un nom présent
dans deux sources lève `SourceError`, les manifestes restant indexés
par nom. Voir README « Sources de contenu » et `entreprise/README.md`.

### Pile d'imports (sens unique)

```text
common, deps.graph
      ↓
assets (catalog, state, sync)              ← ne connaît aucune famille
      ↓                      ↓
project_settings        module_config (jsonc, regions, agents_md)
      ↓                      ↓
settings_config      rule_config, skill_config
      ↓______________________↓
        assets.kinds (registre des familles)
                  ↓
   assets.cli (commande `asset`) → deps.apply (imports différés)
                  ↓
                cli/
```

Le noyau `assets/` ne connaît aucune famille ; chaque famille importe
le noyau ; `assets.kinds` les regroupe ; `deps.apply`, au sommet,
orchestre les familles mais les importe **en différé** (à l'intérieur
des fonctions) — un import de module créerait un cycle. De même,
`assets/catalog.py` et `assets/state.py` n'importent le parseur YAML de
`project_settings` qu'à l'appel. `profile_config/` (profils de session)
reste hors de ce modèle : il s'adresse à `common`, `deps` et
`project_settings`, jamais au moteur d'assets. Règle à respecter quand
on ajoute du code : ou bien suivre le sens de la pile, ou bien importer
en différé.

### Deux modes d'exécution (nominal et historique)

`OPENCODE_PROJECT_RUNTIME` choisit où s'exécute le code (sélecteur dans
`common/runtime.py`, lu par le lanceur bash et par `runner/lifecycle.py`) :

- `container` (**mode nominal**, full container) : image
  `Dockerfile.outillage` (Python 3.13, `mcp[cli]`, `jsonschema[format]`,
  docker-cli + plugin compose, git), le code restant monté depuis le
  checkout **aux mêmes chemins absolus** — les deux modes exécutent donc
  strictement le même code, et les fichiers d'état sont interchangeables ;
- `host` (**historique, à éviter**) : `python3` de l'hôte, venv du
  runner pour le runner MCP. Il ne dispense pas de Docker (le conteneur
  applicatif reste requis) et aucun cas d'installation nominale ne
  justifie Python sur l'hôte : il ne subsiste que pour le développement
  de l'outil lui-même (environnements sans Docker).

La commande `runtime host|container|status` enregistre la préférence du
checkout (fichier `opencode-home/.runtime`, comme `.ports`) ;
`OPENCODE_PROJECT_RUNTIME` reste le forçage par commande et prime sur
le fichier.

**Sans Docker** (environnement sans docker, ex. sandbox d'agent) : dès
que la préférence du checkout est `container`, le lanceur bloque toute
commande (« docker est introuvable », code 127) — seule `runtime`
s'exécute toujours sur l'hôte, pour désactiver le mode précisément quand
il est cassé. Contournement vérifié le 2026-11-24 : invoquer la CLI
directement, `python3 tools/cli/__main__.py <commande>`, qui s'exécute
sur l'hôte sans ré-exécution docker (les dépendances du mode classique
sont alors requises, ex. `jsonschema` pour `validate-context`).
Une commande `<projet>` exige en plus un chemin résolvable (répertoire
existant ou alias `opencode-home/aliases.yaml`) : sans le checkout du
projet à portée, le moteur de la famille s'invoque directement avec
`--config-dir <instance>/.config/opencode` (`assets.cli`,
`profile_config.cli` — constaté le 2026-12-01).

`outillage build` construit l'image ; le lanceur ré-exécute la CLI dans
un conteneur `docker run --rm` (montages : checkout, `$HOME`, `/tmp`,
socket Docker — ouvert avec le groupe du socket hôte, `--group-add`,
car les droits de l'utilisateur ne se transmettent pas au conteneur ;
`DISPLAY`/`XAUTHORITY` sont transmis pour l'interpolation Compose de la
stack OpenCode ; `OPENCODE_TOOLS_MOUNTS` ajoute des `-v src:dst` pour les
projets hors de ces racines) et le runner devient un conteneur
long-lived `opencode-runner-<instance>` (socket dans l'instance home,
comme en mode classique). Le marqueur `OPENCODE_OUTILLAGE=1` (posé par
l'image) empêche la récursion du lanceur.

**État du runner** : seul le backend hôte écrit un fichier
`project-runner.pid` (dans le home de l'instance) ; le backend container
n'en écrit pas, son processus vit dans le conteneur `opencode-runner-<id>`.
`runner_running()` (`tools/runner/lifecycle.py`) juge donc les deux
formes — pid vivant ou `docker inspect` du conteneur — sans regarder le
mode courant, comme `stop_runner` nettoie les deux. `list` et
`start_runner` passent par ce seul point ; juger l'état autrement
affiche « ARRÊTÉ » à tort pour un runner container vivant (défaut
corrigé le 2026-11-16, non-régression dans
`tools/tests/test_runner_lifecycle.py`). Un pid périmé d'un ancien
démarrage hôte est nettoyé au prochain `start_runner`.

**Ne pas sonder le socket par connexion** : `socket_server.py` fait
naître un processus `server.py` par connexion acceptée (relais stdio
vers le serveur MCP) ; chaque essai de connexion comme test de vivacité
en crée donc un, qui meurt à la déconnexion. La sonde juste est
`runner_running()`.

Le mode **nominal** est le mode container (décision du 2026-11-24 : le
full container est le fonctionnement nominal — conteneur applicatif et
conteneur d'outillage ; le mode `host` est historique, à éviter : aucun
cas d'installation nominale ne justifie Python sur l'hôte). Le défaut du
lanceur reste `host` tant
qu'aucune préférence n'est enregistrée ; la bascule de ce défaut et la
vague de suppression du mode classique viendront une fois les critères
de stabilisation atteints (smoke start/status/diagnose, MCP runner,
verrou webtest).

### Diagnostics MCP (`check_modules`)

Les serveurs MCP se connectent **en asynchrone** après le démarrage du
serveur OpenCode (1 à 5 s) : un `opencode mcp list` précoce montre
`pending`, pas une panne. Le diagnostic laisse donc une grâce (5 × 1 s)
par serveur avant de conclure « n'est pas connecté », hors cas « absent
de la configuration », et affiche toujours la photo d'état qui a servi
au jugement. États rencontrés : `connected`, `pending`, `failed: …`,
`needs authentication` (à traiter depuis `/mcps`). La classification est
verrouillée par `tools/tests/test_runner_health.py`.

### Régions générées du `opencode.jsonc`

Le fichier de l'instance n'est jamais écrasé ; seules des régions entre
marqueurs sont régénérées :

- `// BEGIN modules …` — bloc `mcp` (+ `plugins`) ;
- `// BEGIN module-rules …` — entrées `instructions` des règles de
  modules (écrite par `asset generate --type module`) ;
- `// BEGIN rules …` — entrées `instructions` des règles du noyau
  (écrite par `asset generate --type rule`).

Les marqueurs portent le nom de la commande génératrice ; les anciens
marqueurs restent reconnus à la lecture : la région est remplacée au
marqueur près, les instances se remettent à jour d'elles-mêmes. Trois
générations coexistent (2026-11-19) : `boilersuit asset` (courant),
`opencode-project-py asset` et les formes de l'ancien découpage
(`opencode-project module|rule`) — voir
`tools/module_config/{regions,agents_md}.py` et leurs tests de
non-régression.

Les entrées en dehors de ces régions ne sont modifiées que pour
nettoyer les doublons (entrées manuscrites historiques portant un
nom de fichier du catalogue). Le contenu hors régions n'est jamais
touché.

### `AGENTS.md` et le canal `instructions`

Le canal de chargement des règles est le champ `instructions` du
`opencode.jsonc`, entre marqueurs générés par `boilersuit sync`,
`asset generate` et `asset refresh-rules`. Une région `loaded-rules` du
`AGENTS.md` de l'instance assemblait jadis les mêmes textes
(contournement de la régression upstream #51341, champ accepté mais non
consommé) : OpenCode les chargeant à nouveau, elle est **retirée** à la
génération — constaté en session le 2026-11-28, les deux canaux
injectaient les mêmes règles, payées deux fois. Un marqueur résiduel est
signalé par `diagnose` ; `remove_loaded_rules`
(`tools/module_config/agents_md.py`) retire la région (marqueurs
historiques compris, contenu hors région jamais touché). Ne jamais
rétablir l'assemblage.

### Rendu des sorties tableau (`common/render.py`)

Toutes les sorties en tableau (`asset list`, `profile list`,
`boilersuit list`) passent par `common/render.py`, qui garantit une
lecture stable quelle que soit la largeur du terminal :

- **`render_listing(headers, rows, …)`** est le point d'entrée des
  commandes : tableau si les mots entiers tiennent dedans, sinon repli
  vertical ;
- **`render_table`** : en-tête, séparateur tirets, une ligne par
  enregistrement. Les retours de ligne sont **maîtrisés** : une cellule
  trop large repart sur les lignes suivantes, alignée sous sa colonne,
  coupée sur les espaces puis les tirets (casse de mot en dernier
  recours). Le terminal ne reprend jamais la main : ses replis cassent
  l'alignement ;
- **`render_blocks`** : rendu vertical, un bloc par enregistrement
  (première colonne en titre, puis lignes `LIBELLÉ : valeur` à retrait
  pendant). C'est le repli des terminaux étroits, **avec toute
  l'information** — jamais une version résumée.

Resserrement des colonnes en trois paliers (mots entiers → libellés
entiers → tenue dans la largeur) à la proportionnelle du jeu de chaque
colonne : la colonne à contenu long (CHARGE, DÉPEND DE) encaisse
l'essentiel. Largeur cible : celle du terminal (`COLUMNS`), repli fixe
`FALLBACK_WIDTH = 120` pour les sorties pipées.

Conventions : les cellules sont un texte ou un couple `(texte, couleur)`
(ANSI seulement sur TTY, jamais avec `NO_COLOR`) ; les largeurs se
comptent en **caractères affichés** — le padding en octets hérité de
`printf '%-Ns'` du bash désalignait les libellés accentués et a été
retiré. **Aucune troncature** dans ces tableaux (l'ancien `truncate` /
`DESC_MAX` est supprimé) : l'information complète est dans le tableau,
le détail dans les commandes `info` et le `--json` (payload inchangé).
Tests de non-régression du rendu : `tools/tests/test_module_config.py`
(`RenderTableTest`, `RenderBlocksTest`, `RenderListingTest`).

### Conventions de tests

- unittest, sans dépendance externe hormis `jsonschema` (tests de validation
  des settings du projet, ignorés si la bibliothèque est absente) ; fixtures
  en `tempfile` ;
- un fichier de test par famille (`test_rule_config.py`,
  `test_skill_config.py`, `test_module_config.py`,
  `test_settings_config.py`, …) et pour les commandes
  (`test_cli_commands.py`) ;
- les tests de commandes construisent un `Snapshot` explicite
  (`deps.apply.Snapshot`) quand ils veulent maîtriser les états, ou
  passent par `load_snapshot` pour les tests d'intégration avec de
  vrais catalogues factices.
- **Les plugins TypeScript (`plugins/`) ne sont pas couverts** par cette
  suite (pas de harnais TS dans le dépôt). Valider leur logique passe
  par un smoke test qui en extrait les fonctions pures (découpe de la
  source, `new Function`) et les exerce avec `node`, puis par une
  vérification en session réelle. Motif : la logique de masquage du
  plugin `profiles` a ainsi pu être testée sans harnais (2026-11-28) —
  un correctif non testé y serait passé inaperçu.
