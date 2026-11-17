# Contexte de session OpenCode — comportements v2.0.29

> Première rédaction : 2026-11-17, constaté par sondage sur OpenCode
> v2.0.29 (session « profils de session », plugin de test + API).
> Utile à quiconque pilote le contexte d'une session par plugin ou API.
> Les points marqués « écart doc » diffèrent de la documentation V2 en
> ligne : à revérifier à chaque montée de version.

## En bref

Le contexte d'une requête modèle = **4 blocs `system`** (prompt harnais,
info modèle, **bundle de guidance monolithique**, note worktree) + le
fil de messages. Le bundle regroupe le catalogue Code Mode, le listing
des skills, les catalogues MCP et les instructions AGENTS.md — **sans
métadonnée par source**. Le contexte se pilote par les hooks de plugin
(`context`) et les **entrées d'instructions par session** (API).

## En détail

### Entrées d'instructions par session

- API : `PUT|GET|DELETE /api/experimental/session/{id}/instructions/entries[/{key}]`
  (corps `{"value": …}`) ; clé contrainte par
  `^[a-z0-9][a-z0-9._-]*$` — pas de `:`, préférer `profil-rule-commits`
  à `profil:rule:commits`.
- Livraison : messages `role: "system"` portant
  `<context key="…">…</context>`, injectés en frontière de step. Une
  suppression est annoncée (« The context under "…" no longer applies.
  Disregard it. ») — la sémantique de retrait est donc fiable pour un
  changement de contexte en cours de session.
- **Écart doc** : le `ctx` de plugin v2.0.29 n'expose pas
  `ctx.session.instructions.entry` (pourtant décrit) : les plugins
  passent par l'API locale, par ex. le CLI `opencode api` (découverte
  et authentification gérées) — ou par un `fetch` authentifié.

### Hooks et snapshot d'outils

- Hook `context` : événement `{sessionID, model, system, messages,
  options, agent, tools}` ; `system` et `messages` sont mutables ;
  `delete event.tools.<nom>` retire l'outil de la requête sortante —
  l'outil devient injoignable, y compris via Code Mode `execute`.
- Le snapshot d'outils est **figé par requête** : une modification de
  plugin (outils, hooks) ne s'applique qu'à la requête suivante.
- Les outils MCP ne figurent pas dans `event.tools` : ils ne sont
  atteignables qu'au travers du **catalogue Code Mode** (texte du bloc
  système), qui est régulièrement **remplacé par des messages `role:
  "system"`** (« The Code Mode tool catalog has changed. This catalog
  supersedes the previous… ») : un filtrage du catalogue doit traiter le
  bloc système **et** ces messages.
- **Écart doc** : `metadata.experimental.instructions` (sources des
  instructions, décrit côté docs) n'est pas peuplé en v2.0.29 ;
  `event.system` ne porte aucune métadonnée exploitable.

### Plugins

- Chargement à chaud : un fichier ajouté ou édité dans
  `<projet>/.opencode/plugins/` est rechargé par watcher — observable
  dans `~/.local/share/opencode/log/opencode.log` (ligne
  `loading plugin`). Un plugin du dépôt expédié (`plugins/`, ex.
  `plugins/profiles/`) doit être installé dans l'instance pour être
  chargé : c'est le rôle de `plugin_config` (`profile generate`, `sync`).
- Les outils enregistrés par `tool.transform` apparaissent dans le
  snapshot des requêtes suivantes ; les exécuteurs du snapshot courant
  restent ceux du moment du dispatch.
