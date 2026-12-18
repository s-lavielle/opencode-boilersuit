# Métriques de session (consommation de tokens)

> Première rédaction : 2026-12-02 (commande `metrics`, commit 5c3eb1b).
> Concerne `tools/metrics/`, `tools/cli/commands/metrics.py`, et la base
> SQLite d'OpenCode. Constats de durée de vie vérifiés sur l'instance du
> projet à cette date.
> Mise à jour : 2026-12-02 — anatomie du préfixe mesurée et leviers de
> frugalité livrés (session `ses_dc98b3383ffeKrbM9ieSC16W18`).
> Mise à jour : 2026-12-02 — sortie de l'export déplacée hors du
> répertoire projet (`opencode-home/<instance>/metrics/`).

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

- Exporte deux JSONL (une ligne = un objet) dans le HOME d'instance de
  l'outil — `opencode-home/<instance>/metrics/` — :
  `sessions-<horodatage>.jsonl` (agrégats + indicateurs) et
  `messages-<horodatage>.jsonl` (détail par message). `--out <répertoire>`
  surcharge cette destination.
- **Pourquoi hors du projet** (2026-12-02) : ces métriques concernent
  l'outillage boilersuit, pas le projet — elles ne logent plus dans le
  répertoire d'échange du projet (`conventions.exchange_dir`, désormais
  réservé aux fichiers d'échange rangés par jour, `AAAA-MM-JJ`).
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

## Anatomie du préfixe et leviers de frugalité (constat 2026-12-02)

Le `cache_read` cumule le préfixe relu à chaque appel LLM : **tokens
relus ≈ taille du préfixe × nombre d'appels**. Sur la session analysée
(Q&A + production documentaire, 3 tours, 16 appels) : 487 552 tokens
relus pour 2 763 de sortie. La relecture n'est pas un défaut de cache
(`cache_write = 0`, croissance régulière) — c'est l'accumulation.

Composition mesurée du préfixe, message `instructions` de
`session_message` (seq 48) et table `instruction_entry` ; ratio
**≈ 3,2-3,4 octets/token** sur ce contenu FR + code :

| Bloc | Octets | Tokens |
|---|---:|---:|
| Contextes de profil (20 entrées) | 53 321 | ~16 200 |
| — dont corps des skills (7) | 20 538 | ~6 000 |
| — dont module boilersuit/project-runner (`worktrees.md`) | 9 828 | ~2 900 |
| Catalogue Code Mode (schémas différés via `search`) | 3 606 | ~1 060 |
| Présentations MCP (guides condensés) | 1 637 | ~480 |

Leviers livrés (branché sur `feature/frugalite-contexte`, 2026-12-02) :

- **Skills en chargement paresseux** (plugin `profiles`) : installé dans
  l'instance, un skill n'injecte plus son corps — description au
  catalogue `available_skills`, corps à l'invocation (outil `skill`) ;
  repli injecté sinon. Gain : ~6 000 tokens/appel. Voir
  `profils-session.md`.
- **Worktrees, conduite et référence** : `worktrees.md` ramené à ~5,2 ko
  (la conduite), la référence (cycle de vie, branche de travail,
  outillage) vit dans le skill `worktrees-modele`. Gain : ~1 300
  tokens/appel. Voir `worktrees.md`.
- **Frugalité d'exécution** (règle `choix-outils.md`) : appels d'outils
  indépendants parallélisés, inspections agrégées, recherches web
  ciblées — un appel évité économise une relecture complète du préfixe.

Le poste « schémas d'outils MCP » est **clos par la mesure** : le
catalogue Code Mode n'expose qu'une signature représentative par espace
de noms (~3,6 ko pour tous les modules) — restreindre les toolsets
n'allège presque pas le préfixe.

Projection révisée sur session équivalente : C1+C2 ≈ **−18 %** de
`cache_read` (déterministe), jusqu'à **−45…−50 %** avec la frugalité
d'appels (probabiliste) ; le critère « −25 % » demande les deux. À
valider sur une session réelle après `boilersuit profile generate` sur
l'instance : comparer les compteurs `session_v2` et le poids
`instruction_entry`.

## Perspective : collecte continue (non réalisée)

OpenCode charge des plugins qui s'abonnent aux événements de son bus
(`session.updated`, `session.deleted`, `session.idle`,
`session.compacted`, `message.updated`, `tool.execute.before/after`). Un
plugin local pourrait écrire les métriques au fil de l'eau — et intercepter
`session.deleted` pour figer la session **avant** la cascade de
suppression. Complémentaire de l'export (qui rattrape l'existant), non
encore cadré ni implémenté.
