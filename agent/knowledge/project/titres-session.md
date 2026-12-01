# Titres de session

> Première rédaction : 2026-12-01 (règle `titre-session`, commit 9b2cba5).
> Concerne `plugins/ticket-question/`, l'outil `set_session_title`,
> `opencode.session_rename`, et les règles `rules/titre-session.md`,
> `modules/*/rules/session-*.md`.

Le titre d'onglet d'une session est un **indicateur d'état** : sujet en
cours, ou plus rien à reprendre. Il se compose d'un intitulé (le sujet) et
d'un préfixe de statut (la checkmark) — deux propriétaires distincts.

## Composition de l'intitulé

- **Avec ticket** : `set_session_title` (outil du plugin `ticket-question`)
  ne prend que le **numéro** ; le titre vient de l'API de la forge —
  `#<numéro> — <titre du ticket>`, tronqué à 56 caractères (« … »). Jamais
  d'invention de l'agent. La consigne vit dans les règles d'ouverture des
  modules forge (`modules/*/rules/session-*.md`).
- **Sans ticket** : titre libre via `opencode.session_rename` (outil Code
  Mode) ; à défaut, l'auto-titre d'OpenCode nomme la session en ouverture.

## Garde anti-écrasement (`ticket-question`)

L'auto-titre d'OpenCode peut renommer la session après coup : le plugin
stocke le **titre souhaité** (`ctx.storage`) et le ré-impose à chaque
`session.renamed` qui en diffère.

**Renommages volontaires** (2026-12-01) : un titre préfixé « ✓ » — ou un
titre posé **après** un tel titre — est adopté comme titre souhaité, jamais
ré-imposé. Sans cela, la garde écrasait la checkmark de fin de sujet dans
les sessions à ticket. Limite assumée : un auto-titre tardif après la fin
de sujet serait adopté (l'auto-titre d'OpenCode ne se déclenche qu'en
ouverture de session).

## Checkmark de fin de sujet (règle `titre-session.md`)

Quand la session n'a plus de sujet en cours (demande achevée ou refusée,
moment `fin-session`), le titre est préfixé « ✓ » ; dès qu'un nouveau sujet
démarre, le préfixe disparaît. La règle est livrée par le profil
`developpement` et ne touche qu'au **préfixe**, jamais à l'intitulé.

## Où regarder en cas de problème

- les logs du plugin portent `[ticket-question]` : « renommage volontaire »
  (checkmark posée ou reprise) vs « auto-titre détecté … ré-imposition » ;
- `opencode.db` de l'instance (voir `opencode-contexte-session.md`) :
  l'événement `session.renamed` et l'issue réellement affichée.
