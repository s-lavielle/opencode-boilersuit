# host-runner : commandes hôtes pré-déclarées

> Première rédaction : 2026-11-23. Concerne `host-runner/`,
> `modules/host-runner/`, commande `hostcheck`. Procédures d'usage dans
> `modules/host-runner/rules/usage.md`, format du catalogue dans le
> README § « Host-runner : commandes hôtes pré-déclarées ».

## En bref

L'agent n'exécute **jamais** de commande libre sur l'hôte : `host_run`
invoque des **alias nommés** en ne fournissant que des valeurs de
paramètres, validées puis reconduites telles quelles dans une liste
d'arguments exécutée **sans shell**. Deux sources d'alias : la famille de
confiance `boilersuit.*` (embarquée) et le catalogue `host-commands.yaml`
à la racine du projet, édité par l'humain. Le module absorbe les idées
IDEA-014 et IDEA-015 du CHANGELOG.

## En détail

### Pièces et tuyauterie

| Pièce | Rôle |
|---|---|
| `host-runner/src/catalog.py` | format `host-commands.yaml` et validation (refus total si invalide) |
| `host-runner/src/builtin.py` | tier embarqué `boilersuit.*` (trois tiers, non modifiable par le projet) |
| `host-runner/src/hostrun.py` | construction d'argv, exécution sans shell, journal d'audit |
| `host-runner/src/server.py` | serveur MCP `host_list` / `host_run` (FastMCP) |
| `modules/host-runner/` | MCP, fragment Compose (socket dédié), règles d'usage de l'agent |
| `tools/` | hooks de cycle de vie (un relais socket par instance et par runner), commande `hostcheck` |

Sources uniques partagées (zéro duplication) : `project-runner/src/projects.py`
(résolution de la racine enregistrée), `project-runner/src/webtest.py`
(verrou de test), `project-runner/src/socket_server.py` (relais socket,
le chemin du serveur MCP est un argument), `tools/project_settings/yaml.py`
(parseur YAML sous-ensemble).

### Pourquoi ces choix (validés le 2026-11-23)

- **Runner dédié, pas une extension de `project-runner`** : la
  responsabilité de chacun reste nette — `run` vise le conteneur
  applicatif, `host_run` l'hôte (argument déjà posé par IDEA-015).
- **Alias + paramètres nommés, jamais une ligne de commande libre** :
  c'est la contrainte d'isolation portée par la demande ; un placeholder
  `{param}` est un **élément entier** d'argv — la valeur devient un seul
  argument, aucune re-tokenisation possible.
- **Catalogue = fichier YAML dédié par projet** (`host-commands.yaml`) :
  versionné avec le projet, édité par l'humain ; l'agent ne le modifie
  jamais. Chaque paramètre déclare `enum` ou `pattern` (regexp ancrée) ;
  un catalogue invalide est **refusé en bloc** (jamais d'exécution
  partielle).
- **Quatre tiers pour `boilersuit.*`** : lecture toujours autorisée
  (`list`, `validate-context`, `asset list|info`, `worktree list|status`),
  mutations bornées sur les worktrees (`add|remove|close|prune` + actions
  à jeton), effet visible borné (`web.open` : ouverture d'une URL http(s)
  dans le navigateur de l'hôte, voir `ouverture-url.md`) ; **jamais** la
  vie de l'instance (`start`, `restart`, `sync`, `asset enable|disable`…)
  ni l'auto-modification de sa configuration — réservées à l'humain.
- **Jetons** : les actions à jeton `boilersuit.worktree.*` délèguent la
  validation au `webtest.py` de la CLI (référence unique) ; les alias
  projet `requires_lock` exigent le jeton passé à `host_run`, comme
  `project-runner.run`.
- **Audit** : chaque exécution (alias, paramètres, code de sortie) est
  journalisée sur stderr, qui atterrit dans le log de l'instance
  (`opencode-home/<instance>/host-runner.log`).

### Points à connaître

- **Le module fait partie du socle** (`default: true`, avec
  `project-runner`) : activé d'office sur toute instance, et
  `asset disable` le refuse sauf `--force` (décision du 2026-11-23,
  voir README « Socle de modules »).
- **En mode container**, « l'hôte » désigne le périmètre hors conteneur
  OpenCode : les alias s'exécutent dans l'image d'outillage. Les binaires
  du catalogue doivent y exister — le contrôle de chargement (et
  `hostcheck`) vérifie dans l'environnement d'exécution **réel**, donc
  le même catalogue peut être valide en mode classique et rejeté en mode
  container. Conséquence : un alias ne peut pas y ouvrir le navigateur
  de l'utilisateur — c'est le démon d'ouverture qui s'en charge
  (voir `ouverture-url.md`).
- **Parseur YAML** : le sous-ensemble de `tools/project_settings/yaml.py`
  supporte les **séquences en ligne** `[a, "b"]` (ajoutées pour ce
  module), pas les mappings en ligne `{...}`.
- **`project-runner.webtest` est conservé** pour compatibilité ; les
  skills existants ne sont pas migrés.
- **Installation** : venv propre par runner (`INSTALL-dev.md`, ancien
  mode `host`) —
  `host-runner/.venv` n'est nécessaire que si le module est actif.
