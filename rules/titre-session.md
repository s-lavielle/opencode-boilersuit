---
description: "Titre de session : marquer la fin de sujet"
default: true
---

# Titre de session : marquer la fin de sujet

Le titre d'onglet dit, sans ouvrir la session, s'il reste quelque chose à
reprendre. Quand la session **n'a plus de sujet en cours**, le titre change :
il est préfixé d'une checkmark — `✓ <titre courant>`.

## Poser la checkmark

Quand la demande courante est **achevée ou refusée** et qu'aucun sujet n'est
en cours — le moment du skill `fin-session` (question « autre demande ») —
renommer la session avec le préfixe « ✓ » :

- outil `opencode.session_rename` (titre libre) ;
- le titre courant est conservé tel quel après le préfixe (ex.
  `✓ #123 — Titre du ticket`) : la checkmark porte le statut, pas
  l'intitulé.

La composition de l'intitulé (« #numéro — titre », via `set_session_title`)
reste portée par les règles de module forge (session-gitlab / session-github) :
cette règle ne touche qu'au préfixe, jamais à l'intitulé.

## Retirer la checkmark

Dès qu'un **nouveau sujet démarre** dans la même session (nouvelle demande,
nouveau ticket), le titre redevient celui du sujet courant, **sans préfixe** :
`set_session_title` (ticket) ou `opencode.session_rename` (titre libre) le
reprennent naturellement. Un préfixe qui survivrait à un nouveau sujet mentirait
sur le statut : le retirer fait partie du renommage de reprise.

## Pourquoi

Le statut se lit à l'onglet : une session préfixée n'a plus de sujet en cours,
elle peut être rangée sans être ouverte. Le préfixe est un état, jamais un
intitulé — et il ne se pose qu'à la fin d'un sujet, pas avant.
