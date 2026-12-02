# Métriques de session (consommation de tokens)

> Première rédaction : 2026-12-02 (commande `metrics`, commit 5c3eb1b).
> Concerne `tools/metrics/`, `tools/cli/commands/metrics.py`, et la base
> SQLite d'OpenCode. Constats de durée de vie vérifiés sur l'instance du
> projet à cette date.

Les sessions OpenCode consomment des tokens (entrée, sortie, raisonnement,
cache) et OpenCode **capture déjà ces métriques** dans sa base SQLite. La
commande `boilersuit metrics` les relit en lecture seule et les fige en
instantanés exploitables pour un cycle d'amélioration continue de la
consommation.

## Source : la base OpenCode

- Emplacement : `<HOME instance>/.local/share/opencode/opencode.db`
  (HOME d'instance = `opencode-home/<nom>-<hash>`, voir
  `architecture-execution.md`).
- **Toujours ouvrir en lecture** (`file:…?mode=ro`) : le serveur OpenCode
  écrit dedans en continu.
- Table `session_v2` : agrégats par session — `cost`, `tokens_input`,
  `tokens_output`, `tokens_reasoning`, `tokens_cache_read`,
  `tokens_cache_write`, modèle, agent, horodatages.
- Table `session_message` : un par message, champ `data` en JSON interne —
  tokens/cost par réponse assistant, horodatages `created` / `firstToken` /
  `streamed`, appels d'outils dans `content` (items `type: "tool"`).
- Le schéma est **interne à OpenCode** : il bouge d'une version à l'autre
  (la table s'appelle déjà `session_v2`, un répertoire `storage/migration`
  existe). Tout lecteur doit tolérer colonnes et champs absents.

## Commande `boilersuit metrics <projet> [--out <répertoire>]`

- Exporte deux JSONL (une ligne = un objet) dans le répertoire d'échange
  du projet (`conventions.exchange_dir`, défaut `tmp`) sous `metrics/` :
  `sessions-<horodatage>.jsonl` (agrégats + indicateurs) et
  `messages-<horodatage>.jsonl` (détail par message).
- Indicateurs dérivés : `tokens_total`, `cache_hit_ratio`
  (`cache_read / (cache_read + input)` — un ratio qui baisse signale des
  relectures de contexte évitables), `output_ratio`, `turns` (messages
  assistant), `tool_calls`, `duration_s`, `first_token_latency_ms`.
- Repli : colonnes tokens absentes de `session_v2` → totaux calculés sur
  les messages, signalés par un avertissement. Un export n'échoue jamais
  sur une donnée manquante (tests de dégradé dans
  `tools/tests/test_metrics.py`).

## Durée de vie des données (constat 2026-12-02)

- Aucune purge automatique observée sur ~2 mois : les messages des
  sessions les plus anciennes sont toujours tous présents ; les sessions
  « archivées » (`time_archived`) restent en base.
- Mais la donnée reste **vivante et fragile** : la suppression d'une
  session dans l'UI efface ses messages en cascade (`ON DELETE CASCADE`),
  la compaction réécrit l'historique (`session.compacted`), et une montée
  de version peut migrer le schéma. Le cycle d'amélioration s'appuie donc
  sur les **instantanés exportés**, pas sur la base elle-même.

## Perspective : collecte continue (non réalisée)

OpenCode charge des plugins qui s'abonnent aux événements de son bus
(`session.updated`, `session.deleted`, `session.idle`,
`session.compacted`, `message.updated`, `tool.execute.before/after`). Un
plugin local pourrait écrire les métriques au fil de l'eau — et intercepter
`session.deleted` pour figer la session **avant** la cascade de
suppression. Complémentaire de l'export (qui rattrape l'existant), non
encore cadré ni implémenté.
