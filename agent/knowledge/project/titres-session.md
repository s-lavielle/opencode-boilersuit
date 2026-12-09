# Titres de session

> Première rédaction : 2026-12-01 (règle `titre-session`, commit 9b2cba5).
> Concerne `plugins/ticket-question/`, l'outil `set_session_title`,
> `opencode.session_rename`, et les règles `rules/titre-session.md`,
> `modules/*/rules/session-*.md`.

Le titre d'onglet d'une session est un **indicateur d'état** : travail en
cours, interaction attendue de l'utilisateur, ou plus rien à reprendre —
et, pour le sujet en cours, l'avancement `[n/m]`. Il se compose d'un
intitulé (le sujet) et d'un préfixe de statut (« ▶ », « ? », « ✓ » suivi
du compteur d'étapes quand il existe) — deux propriétaires distincts.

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

**Renommages volontaires** (2026-12-01, étendu aux marqueurs d'état le
2026-12-09) : un titre préfixé « ✓ », « ? » ou « ▶ » — compteur « [n/m] »
compris, ou un titre posé **après** un tel titre — est adopté comme titre
souhaité, jamais ré-imposé. Sans cela, la garde écrasait les marqueurs
d'état dans les sessions à ticket.
Limite assumée : un auto-titre tardif après un marqueur serait adopté
(l'auto-titre d'OpenCode ne se déclenche qu'en ouverture de session).

## Marqueurs d'état (règle `titre-session.md`)

La règle est livrée par le profil `developpement` et ne touche qu'au
**préfixe**, jamais à l'intitulé — un marqueur d'état à la fois (« ▶ »,
« ? », « ✓ »), suivi du compteur d'étapes `[n/m]` **décorrélé** de lui
(`▶ [2/5] …`, `? [2/5] …`, `✓ [5/5] …`) :

- **« ▶ » — travail en cours** (2026-12-09) : posé au lancement d'une
  séance de travail sur le sujet, retiré par le « ? » ou la checkmark.
- **« ? » — interaction attendue** (2026-12-09) : posé dès que l'agent
  formule une demande explicite à l'utilisateur (question posée, choix à
  arbitrer, validation de commit, confirmation) et retiré dès sa réponse —
  deux gestes explicites de renommage. Ne se pose pas à chaque fin de tour.
- **« ✓ » — fin de sujet** : posé quand la demande est achevée ou refusée
  (moment `fin-session`), retiré dès qu'un nouveau sujet démarre ; il
  remplace un « ▶ » ou un « ? » éventuel (la fin de sujet l'emporte).

**Compteur d'étapes `[n/m]`** (2026-12-09) : évalué au lancement du travail
(nombre d'étapes envisagées, `[1/1]` pour une séance d'une seule étape),
mis à jour à chaque étape franchie et à chaque réévaluation du total
(`[2/5]` → `[2/6]`) ; il suit le marqueur quel qu'il soit et tombe avec le
sujet (nouveau sujet : préfixe entier retiré, nouvelle évaluation).

## Où regarder en cas de problème

- les logs du plugin portent `[ticket-question]` : « renommage volontaire »
  (marqueur d'état posé ou repris) vs « auto-titre détecté … ré-imposition » ;
- `opencode.db` de l'instance (voir `opencode-contexte-session.md`) :
  l'événement `session.renamed` et l'issue réellement affichée.
