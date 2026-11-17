# Architecture de l'outillage (`tools/`)

> Première rédaction : 2026-11-12.

## En bref

La commande de référence est **`./opencode-project-py`** (Python,
`tools/`) ; l'ancien script bash `./opencode-project` est **déprécié**
(conservé pour compatibilité). Les deux partagent les mêmes fichiers
d'état. Le code Python est découpé en paquets par domaine ; les
catalogues (module_config, skill_config, rule_config) s'empilent dans
un sens unique d'import, les imports croisés vers le haut étant
**différés** pour éviter les cycles. Le code s'exécute sur l'hôte (mode
classique, défaut) ou dans l'image d'outillage (mode container, en
stabilisation) — voir « Deux modes d'exécution » plus bas.

## En détail

### Carte des paquets

| Paquet | Rôle |
|---|---|
| `common/` | noyau partagé (console, chemins, sources de catalogue, git, erreurs, choix du runtime) |
| `instance/` | identité d'instance (hash du chemin), `.env.d/`, ports, HOME |
| `compose/` | unique frontière Docker (stacks projet + image d'outillage) |
| `runner/` | runner MCP (backends hôte et container), diagnostics |
| `worktrees/` | worktrees, lots de travail et verrou d'essai (voir `knowledge/project/worktrees.md`) |
| `deps/` | système de dépendances (graph, plan, apply) |
| `module_config/`, `skill_config/`, `rule_config/` | les trois catalogues de dispositifs |
| `context_config/` | catalogue des fragments de contexte (`contexts/`), schéma d'instance généré (voir `knowledge/project/contexte-projet.md`) |
| `project_context/` | contexte projet (présence + validation JSON Schema) + parseur YAML minimal |
| `cli/` | commandes Python (`opencode-project-py`) |

Chaque catalogue a un shim `tools/<nom>.py` qui exécute le paquet
`tools/<nom>/` (le bash appelle le shim). Les tests vivent dans
`tools/tests/` (`python3 -m unittest discover -s tools -p 'test_*.py'`),
sans dépendance externe hormis `jsonschema` (validation du contexte projet).

### Catalogues multi-sources

Les catalogues de règles et de skills se chargent depuis **plusieurs
racines** (« sources ») : `generique` (le dépôt lui-même) et
`entreprise/` (couche entreprise). `common/sources.py` normalise des
paires `(id, répertoire)` (valeurs CLI `id=chemin` répétables, un chemin
nu rattaché à `generique` pour l'interface historique) ; un nom présent
dans deux sources lève `SourceError`, les manifestes restant indexés par
nom. Les modules restent mono-source (`--modules-dir`). Voir README
« Sources de contenu » et `entreprise/README.md`.

### Pile d'imports (sens unique)

```text
project_context ← module_config ← skill_config ← rule_config
                            ↑            ↑
                         deps.graph, deps.plan, deps.apply
```

`context_config/` (catalogue des fragments de contexte) importe
`project_context` et `module_config` : même sens, il se place au-dessus
des deux.

`deps.apply` est au sommet : il orchestre les trois catalogues mais les
importe **en différé** (à l'intérieur des fonctions) — un import de
module créerait un cycle, `skill_config` important déjà `module_config`.
Règle à respecter quand on ajoute un code qui en touche un autre : ou
bien suivre le sens de la pile, ou bien importer en différé.

### Deux modes d'exécution (transition)

`OPENCODE_PROJECT_RUNTIME` choisit où s'exécute le code (sélecteur dans
`common/runtime.py`, lu par le lanceur bash et par `runner/lifecycle.py`) :

- `host` (défaut, **mode classique**) : `python3` de l'hôte, venv du
  runner pour le runner MCP ;
- `container` (**mode container**) : image `Dockerfile.outillage`
  (Python 3.13, `mcp[cli]`, `jsonschema[format]`, docker-cli + plugin
  compose, git), le code restant monté depuis le checkout **aux mêmes
  chemins absolus** — les deux modes exécutent donc strictement le même
  code, et les fichiers d'état sont interchangeables.

La commande `runtime host|container|status` enregistre la préférence du
checkout (fichier `opencode-home/.runtime`, comme `.ports`) ;
`OPENCODE_PROJECT_RUNTIME` reste le forçage par commande et prime sur
le fichier.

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

Le mode classique reste la référence tant que le mode container n'est
pas stabilisé ; la vague de suppression du mode classique viendra
ensuite, une fois les critères de stabilisation atteints (smoke
start/status/diagnose, MCP runner, verrou webtest).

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
  modules (écrite par `module generate`) ;
- `// BEGIN rules …` — entrées `instructions` des règles du noyau
  (écrite par `rule generate`).

Les entrées en dehors de ces régions ne sont modifiées que pour
nettoyer les doublons (entrées manuscrites historiques portant un
nom de fichier du catalogue). Le contenu hors régions n'est jamais
touché.

### `AGENTS.md` et le contournement #51341

OpenCode v2 n'injecte pas les entrées `instructions` en session
(régression upstream #51341). Contournement : le contenu des fichiers
listés est assemblé dans une région générée du `AGENTS.md` de
l'instance (`<!-- BEGIN loaded-rules … -->`), par `opencode-project
sync`, `rule generate`, `module generate` et `module refresh-rules`.
`instructions` reste la liste de référence ; le `AGENTS.md` n'en est
que le transport. Retour arrière prévu : supprimer la région quand
OpenCode rechargera `instructions`.

### Conventions de tests

- unittest, sans dépendance externe hormis `jsonschema` (tests de validation
  du contexte projet, ignorés si la bibliothèque est absente) ; fixtures
  en `tempfile` ;
- un fichier de test par paquet (`test_deps*.py`, `test_skill_config.py`,
  `test_rule_config.py`, `test_module_config.py`, …) ;
- les tests de commandes construisent un `Snapshot` explicite
  (`deps.apply.Snapshot`) quand ils veulent maîtriser les états, ou
  passent par `load_snapshot` pour les tests d'intégration avec de
  vrais catalogues factices.
