# Contexte de session OpenCode — comportements v2.0.29

> Première rédaction : 2026-11-17, constaté par sondage sur OpenCode
> v2.0.29 (session « profils de session », plugin de test + API).
> Utile à quiconque pilote le contexte d'une session par plugin ou API.
> Les points marqués « écart doc » diffèrent de la documentation V2 en
> ligne : à revérifier à chaque montée de version.
>
> Ici, « contexte » désigne le contexte de **session** : les paramètres
> du projet sont les **settings** (ancien nom « contexte projet »,
> abandonné le 2026-11-25 — voir `settings-projet.md`).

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

### Règles d'ouverture et rappels synthétiques

- Une règle d'ouverture (« au premier message, fais ceci ») livrée dans
  le bundle AGENTS.md peut être **sautée par le modèle** — constaté en
  session réelle (2026-11-17) : la règle était dans les instructions,
  les outils disponibles, et l'agent a quand même priorisé une
  clarification de la demande.
- Un **message synthétique** d'ouverture (`ctx.session.synthetic`, repli
  `ctx.session.prompt` en `delivery: "queue"`) est en revanche suivi :
  c'est le mécanisme fiable pour déclencher un comportement de début de
  session (patron `plugins/session-status-to-title`, repris par
  `plugins/profiles`).

### Diagnostiquer une session d'une instance

La base `opencode.db` de l'instance (`<home>/.local/share/opencode/`,
lecture seule via `python3 -m sqlite3` ou le module `sqlite3`) permet
de voir ce qu'une session a **réellement** fait : `session_v2` (sessions),
`session_message` (messages, `data` JSON avec les parts `text` / `tool` /
`reasoning`), `instruction_state` (hash des instructions chargées —
comparer deux sessions montre si une règle y figurait). Outil précieux
quand une règle « ne marche pas » : distinguer le cas où elle n'était
pas dans le contexte de celui où le modèle l'a ignorée.

## Montée de version — points de vigilance (2026-11-20)

Faits collectés en préparation de la montée 2.0.29 → 2.3.2 :

- le correctif **#60102** (erreurs MCP avalées, cf. `errata.md`) est
  inclus **depuis 2.2.1** ; la dernière version est **2.3.2** (2026-11-18)
  ; le paquet `@opencode/cli-linux-x64` conserve `package/bin/opencode`
  — le chemin d'installation du Dockerfile est inchangé ;
- les migrations de `opencode.db` sont **unidirectionnelles** : sauvegarder
  les bases avant montée, tout retour arrière exige une restauration ;
- les plugins installés (`<config-dir>/plugins/`) sont des **copies** du
  dépôt, régénérées par `boilersuit sync|start|restart` (ou `profile
  generate`) : un changement de plugin dans le dépôt — renommage,
  correction, nouveau comportement — n'est actif sur l'instance qu'après
  cette régénération (constat 2026-12-12 : le plugin renommé
  `session-status-to-title` ne remplacera l'ancien `ticket-question` qu'au
  prochain `sync`) ; l'ancien répertoire installé reste **chargé** tant
  qu'il n'est pas supprimé : la V2 auto-découvre tout le répertoire
  `plugins/` de la config, la liste `opencode.jsonc` ne filtre rien
  (constat 2026-12-15 : l'ancien `ticket-question` tournait en
  parallèle du nouveau plugin, et sa garde anti-écrasement périmée —
  regex différente, ré-imposition de l'ancien titre — ré-écrasait les
  titres : sessions réduites à leur seul marqueur). **Traité le
  2026-12-15** : `plugin_config.install` purge désormais les répertoires
  de plugins absents du catalogue (signalés à la synchro) ; la règle
  `cloture-session-developpement` ajoute la resynchronisation de
  l'instance à son point de contrôle, pour que la propagation ne
  s'oublie plus ;
- les **plugins maison** (`profiles`, `session-status-to-title`) sont à revérifier
  après montée : l'API de plugin évolue (2.3.0 exporte `Tool` depuis
  `@opencode/plugin/effect`), et `session-status-to-title`/`profiles` utilisent
  l'API **expérimentale** `/api/experimental/session/…` — vérifier la
  question d'ouverture, le renommage de session et l'injection des règles ;
- stratégie recommandée : montée **pilote sur une instance** (batterie de
  vérifs `diagnose` + plugins + appels MCP), puis généralisation ;
- les points « écart doc » de ce document sont à **revérifier sur la
  version montée**.

État d'exécution (2026-11-20) :

- version cible confirmée (`latest` npm de `@opencode/cli-linux-x64` =
  2.3.2) ; changement **commité** (`build(docker) — OpenCode 2.0.29 →
  2.3.2`, branche `feature/montee-opencode-2.3.2` : Dockerfile + doc) ;
- backups des trois `opencode.db` faits via l'**API SQLite `backup`** :
  une copie `cp` d'une base en **mode WAL** (fichiers `-shm`/`-wal`
  présents) est incohérente — toujours sauvegarder une base vivante par
  l'API (rectifié le 2026-11-20, la recette du brief disait `cp`) ;
- la suite (build/restart pilote stgs, vérifs, retest `mail-imap`,
  généralisation) est **déléguée à l'hôte** — `build`/`restart` y sont
  seuls exécutables, voir `architecture-execution.md` : procédure et
  rollback dans `tmp/runbook-montee-opencode-2.3.2.md` (éphémère) ;
- **2026-11-21 : montée effectuée** ; le comportement des envois de
  mails est corrigé — les MCP mail fonctionnent sur la version montée
  (constat utilisateur, voir `errata.md`).
