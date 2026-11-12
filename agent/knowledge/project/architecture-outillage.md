# Architecture de l'outillage (`tools/`)

> Première rédaction : 2026-11-12.

## En bref

La commande de référence est **`./opencode-project-py`** (Python,
`tools/`) ; l'ancien script bash `./opencode-project` est **déprécié**
(conservé pour compatibilité). Les deux partagent les mêmes fichiers
d'état. Le code Python est découpé en paquets par domaine ; les
catalogues (module_config, skill_config, rule_config) s'empilent dans
un sens unique d'import, les imports croisés vers le haut étant
**différés** pour éviter les cycles.

## En détail

### Carte des paquets

| Paquet | Rôle |
|---|---|
| `common/` | noyau partagé (console, chemins, git, erreurs) |
| `instance/` | identité d'instance (hash du chemin), `.env.d/`, ports, HOME |
| `compose/` | unique frontière Docker |
| `runner/` | runner MCP, diagnostics |
| `worktrees/` | worktrees, lots de travail et verrou d'essai (voir `knowledge/project/worktrees.md`) |
| `deps/` | système de dépendances (graph, plan, apply) |
| `module_config/`, `skill_config/`, `rule_config/` | les trois catalogues de dispositifs |
| `project_context/` | contexte projet (présence + validation JSON Schema) + parseur YAML minimal |
| `cli/` | commandes Python (`opencode-project-py`) |

Chaque catalogue a un shim `tools/<nom>.py` qui exécute le paquet
`tools/<nom>/` (le bash appelle le shim). Les tests vivent dans
`tools/tests/` (`python3 -m unittest discover -s tools -p 'test_*.py'`),
sans dépendance externe hormis `jsonschema` (validation du contexte projet).

### Pile d'imports (sens unique)

```text
project_context ← module_config ← skill_config ← rule_config
                            ↑            ↑
                         deps.graph, deps.plan, deps.apply
```

`deps.apply` est au sommet : il orchestre les trois catalogues mais les
importe **en différé** (à l'intérieur des fonctions) — un import de
module créerait un cycle, `skill_config` important déjà `module_config`.
Règle à respecter quand on ajoute un code qui en touche un autre : ou
bien suivre le sens de la pile, ou bien importer en différé.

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
