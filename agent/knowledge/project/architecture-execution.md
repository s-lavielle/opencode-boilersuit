# Architecture d'exécution : où s'exécutent les commandes

> Première rédaction : 2026-11-12. Concerne le montage des instances
> (`compose.yaml`), le module `project-runner` et l'usage de la CLI.

## En bref

Trois contextes d'exécution : le **conteneur OpenCode** (où vit
l'agent), le **conteneur `app`** (la stack du projet géré) et
l'**hôte** (CLI `opencode-project-py` et runner MCP) — qui, en **mode
container**, devient l'image d'outillage (même montage, mêmes chemins ;
voir `architecture-outillage.md`, « Deux modes d'exécution »). Les opérations
git sur les worktrees doivent voir les chemins hôte : elles
s'exécutent côté hôte, jamais depuis `app`.

## En détail

### Montage de l'instance

Le conteneur OpenCode ne monte que :

- `${OPENCODE_PROJECT}` — le projet, **au même chemin** que côté hôte
  (les chemins git restent valides des deux côtés) ;
- `${OPENCODE_HOME}:/tmp/opencode-home` — données et configuration de
  l'instance.

Le checkout d'opencode-boilersuit n'y est pas monté : la CLI
`opencode-project-py` n'est donc **pas accessible** depuis une session
de projet géré (elle y est remplacée par le MCP `project-runner` et par
`git` direct).

### Le MCP `project-runner`

```text
agent (conteneur OpenCode) → proxy Node (conteneur) → socket Unix → runner Python (hôte ou image d'outillage)
```

- `project-runner.run` exécute la commande dans le conteneur `app`
  (`docker exec`) — `requires_lock` / `token` y déclarent la dépendance
  au code modifié ;
- `project-runner.webtest` (reserve / activate / restore / release /
  status / force) s'exécute **côté runner** (hôte en mode classique,
  conteneur d'outillage en mode container) : c'est le seul canal de
  verrou depuis une session de projet géré.

### Conséquences pour les agents

- **Worktrees depuis une session de projet géré** : par `git` direct
  (le projet est monté au même chemin, le `gitdir` reste valide) ; les
  commandes `worktree add|remove|close|prune` de la CLI sont réservées
  aux contextes où la CLI est présente (session opencode-boilersuit, hôte).
- **Jamais depuis `app`** : un `git worktree add` exécuté dans le
  conteneur applicatif écrit un `gitdir` invalide côté hôte.
- La purge des lots livrés (voir `worktrees.md`) n'est déclenchée ni par
  `project-runner.webtest` ni depuis les sessions gérées.
