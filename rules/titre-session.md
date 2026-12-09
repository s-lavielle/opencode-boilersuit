---
description: "Titre de session : marquer l'état (interaction attendue, fin de sujet)"
default: true
---

# Titre de session : marquer l'état

Le titre d'onglet dit, sans ouvrir la session, où en est la session : un
travail en cours, une interaction attendue de l'utilisateur, ou plus rien à
reprendre. Ce statut est un **préfixe** posé devant l'intitulé existant —
deux marqueurs, deux états :

- `? <intitulé en place>` — une **interaction est attendue** de
  l'utilisateur ;
- `✓ <intitulé en place>` — la session **n'a plus de sujet en cours**.

Discipline commune aux deux marqueurs :

- le marqueur est un **état** posé devant l'intitulé existant, quel qu'il
  soit, sans jamais le modifier ; session sans intitulé : en composer un
  minimal, repris du sujet traité ;
- l'intitulé lui-même n'est pas du ressort de cette règle : il se compose
  là où il est pris en charge (règles de module forge, qui le tirent du
  ticket) ;
- les deux marqueurs ne cohabitent pas : un seul préfixe à la fois.

## Poser le « ? » — une interaction est attendue

Dès que l'agent formule une demande **explicite** à l'utilisateur et attend
sa réponse — question posée, choix à arbitrer, validation de commit,
confirmation demandée, décision bloquante —, préfixer le titre de la marque
« ? » (outil `opencode.session_rename`). Le marqueur reste tant que la
réponse n'est pas venue.

Ne pas le poser à chaque fin de tour : seul un échange explicite attendu le
justifie — pas le simple fait que la main soit à l'utilisateur.

## Retirer le « ? »

Dès que l'interaction est levée — réponse reçue, question tranchée —, le
titre redevient celui du sujet courant, **sans préfixe** : action explicite,
pas un effet attendu, dès la réponse et sans attendre la suite. Un « ? » qui
survit à sa réponse ment sur le statut.

## Poser la checkmark — fin de sujet

Quand la demande courante est **achevée ou refusée** et qu'aucun sujet n'est
en cours, préfixer le titre de la marque « ✓ » (outil
`opencode.session_rename`) :

- le point d'exécution est le skill `fin-session` ; la clôture peut aussi se
  jouer **hors skill** — refus de le jouer, « la session est terminée »,
  « ne fait plus rien » : dès qu'une clôture est ainsi constatée, poser la
  checkmark, même sans passer par lui ;
- elle **remplace** un « ? » éventuel : la fin de sujet l'emporte, la
  session peut être rangée — l'interaction de clôture (« autre demande ? »)
  ne rouvre pas un sujet.

## Retirer la checkmark

Dès qu'un **nouveau sujet démarre** dans la même session (nouvelle demande,
nouveau ticket), le titre redevient celui du sujet courant, **sans préfixe** —
et c'est une action explicite, pas un effet attendu : premier geste du
nouveau sujet, renommer le titre sans le marqueur. Ne pas compter sur un
renommage qui « viendra » (le renommage par ticket ne se déclenche pas hors
ticket) : un `✓` qui survit à un nouveau sujet ment sur le statut.

## Pourquoi

Le statut se lit à l'onglet : « ? » dit que la session demande quelque chose
et attend une réponse, « ✓ » qu'elle n'a plus de sujet en cours et peut être
rangée sans être ouverte ; sans préfixe, le travail est en cours. Le préfixe
est un état, jamais un intitulé — et il ne se pose qu'au moment où l'état
change, pas avant.
