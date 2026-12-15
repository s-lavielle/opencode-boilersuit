# Titres de session

> Première rédaction : 2026-12-01 (règle `titre-session`, commit 9b2cba5).
> Refonte 2026-12-12 : les marqueurs d'état sont posés par le plugin sur
> événements (fin de la discipline d'agent), compteur `[n/m]` retiré.
> Concerne `plugins/session-status-to-title/`, l'outil `set_session_title`,
> `opencode.session_rename`, et les règles `rules/titre-session.md`,
> `modules/*/rules/session-*.md`.

Le titre d'onglet d'une session est un **indicateur d'état** : exécution
en cours, attente de l'utilisateur, exécution interrompue, ou plus rien
à reprendre. Il se compose d'un intitulé (le sujet) et d'un préfixe
d'état (« ▶ », « ? », « ✕ », « ✓ ») — deux propriétaires distincts : le
plugin tient le préfixe, l'agent tient l'intitulé.

## Composition de l'intitulé

- **Avec ticket** : `set_session_title` (outil du plugin `session-status-to-title`)
  ne prend que le **numéro** ; le titre vient de l'API de la forge —
  `#<numéro> — <titre du ticket>`, tronqué à 56 caractères (« … »). Jamais
  d'invention de l'agent. La consigne vit dans les règles d'ouverture des
  modules forge (`modules/*/rules/session-*.md`). Le marqueur d'état
  courant est préservé (« ▶ #12 — … » en travail).
- **Sans ticket** : titre libre via `opencode.session_rename` (outil Code
  Mode) ; à défaut, l'auto-titre d'OpenCode nomme la session en ouverture.

## Marqueurs d'état (règle `titre-session.md`) — posés par le plugin

Le moteur de marqueurs vit dans `plugins/session-status-to-title` (le
propriétaire du titre) : les préfixes sont posés **sur événements**, à
l'insu de l'agent — fini les marqueurs oubliés ou posés en retard :

- **« ▶ » — exécution en cours** : posé à `session.execution.started`,
  retiré à la fin du tour. Le marqueur suit le **cycle d'exécution**, pas
  les outils (arbitrage 2026-12-15 : l'ancien déclencheur « premier outil
  de travail » laissait « ▶ » collé après le tour, alors que la session
  attendait déjà l'utilisateur).
- **« ? » — attente utilisateur** : posé quand un tour se termine
  (`session.execution.succeeded` / `failed`) — ce qui couvre les
  **questions posées en prose** (constat 2026-12-15 : une demande de
  validation en fin de message n'avait aucun marqueur, seul l'outil
  `question` étant visible du moteur). Aussi posé à l'appel de l'outil
  `question`, retiré à sa réponse (retour au marqueur précédent) ; les
  questions posées en prose, sans l'outil, ne sont plus un angle mort.
- **« ✕ » — interrompu** : posé à `session.execution.interrupted` (cause
  quelconque — utilisateur ou agent, `data.reason` : user, shutdown,
  superseded, inactivity). Retiré à la reprise : `execution.started`
  repart en « ▶ », un nouveau prompt retire le préfixe **en gardant
  l'intitulé** (le sujet reprend, ce n'est pas un nouveau).
- **« ✓ » — plus de sujet en cours** : posé à l'invocation du skill
  `fin-session`. **Deux déclencheurs**, car l'outil `skill` de session
  n'émet **aucun** `session.skill.activated` (constat 2026-12-14, probe
  événementielle) : le hook `tool.execute.before` (outil `skill`,
  `input.id` = `fin-session`) pour le chemin réel, l'événement
  `session.skill.activated` pour la route API `/skill`. **Le `✓` tient
  jusqu'au prochain sujet** : les opérations de clôture qui suivent
  (vérifications, contrôles) ne le retirent pas (constat 2026-12-14 : le
  hook de travail rebasculait en « ▶ » sur la moindre commande). Hors
  skill (clôture constatée : « la session est terminée »), un renommage
  manuel « ✓ … » reste le recours.
- **Nouveau sujet** : un prompt utilisateur qui suit « ✓ » retire le
  préfixe automatiquement.

États internes (`ctx.storage`, clé `mark:<session>`) : `idle`, `working`,
`waiting`, `interrupted`, `done`, avec l'intitulé en base. L'ancien
compteur d'étapes `[n/m]` est **retiré** (2026-12-12) : sémantique, non
automatisable, il reposait sur la discipline de l'agent. `STATUS_MARK` le
reconnaît encore pour normaliser les vieux titres qui en portent un.

## Garde anti-écrasement (`session-status-to-title`)

L'auto-titre d'OpenCode peut renommer la session après coup : le plugin
stocke le **titre souhaité** (`ctx.storage`) et le ré-impose à chaque
`session.renamed` qui en diffère. La garde distingue désormais trois cas
(2026-12-12) :

1. **Renommage par outil** (`session_rename`) — volontaire : l'intitulé
   est adopté, le marqueur courant préservé ; si le titre porte un
   marqueur, l'état change avec lui. Détecté par le hook
   `execute.before` (drapeau à 10 s), pas par supposition.
2. **Titre marqué** (« ✓ », « ? », « ▶ », « ✕ », compteur hérité) —
   adopté comme renommage d'état, l'état interne suit.
3. **Titre nu sans renommage volontaire** — auto-titre : son texte
   devient le nouvel **intitulé** et le marqueur courant est ré-imposé
   (« ▶ auto-titre » plutôt qu'un préfixe perdu). Ancienne limite
   « un auto-titre tardif après un marqueur serait adopté » : levée.

Sans marqueur courant ni titre souhaité, le titre est adopté tel quel.

## Où regarder en cas de problème

- les logs du plugin portent `[session-status-to-title]` : « renommage
  volontaire », « renommage d'état », « auto-titre … marqueur préservé »
  vs « ré-imposition » ;
- `opencode.db` de l'instance (voir `opencode-contexte-session.md`) :
  l'événement `session.renamed` et l'issue réellement affichée ;
- `tools/tests/test_title_guard.py` : la regex `STATUS_MARK`, lue dans la
  source du plugin, et ses cas de non-régression.
