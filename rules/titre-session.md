---
description: "Titre de session : marquer la fin de sujet"
default: true
---

# Titre de session : marquer la fin de sujet

Le titre d'onglet dit, sans ouvrir la session, s'il reste quelque chose à
reprendre. Quand la session **n'a plus de sujet en cours**, le titre change :
il est préfixé d'une checkmark — `✓ <intitulé en place>`.

## Poser la checkmark

Une session dont la production n'est pas réglée (règle
`cloture-session-developpement`) a un sujet en cours : tant qu'un travail
non commité traîne, pas de checkmark.

Quand la demande courante est **achevée ou refusée** et qu'aucun sujet n'est
en cours, préfixer le titre de la marque « ✓ » (outil
`opencode.session_rename`) :

- le marqueur est un **état** posé devant l'intitulé existant, quel qu'il
  soit, sans jamais le modifier ; session sans intitulé : en composer un
  minimal, repris du sujet traité ;
- l'intitulé lui-même n'est pas du ressort de cette règle : il se compose
  là où il est pris en charge (règles de module forge, qui le tirent du
  ticket).

Le point d'exécution est le skill `fin-session` ; la clôture peut aussi se
jouer **hors skill** — refus de le jouer, « la session est terminée »,
« ne fait plus rien » : dès qu'une clôture est ainsi constatée, poser la
checkmark, même sans passer par lui.

## Retirer la checkmark

Dès qu'un **nouveau sujet démarre** dans la même session (nouvelle demande,
nouveau ticket), le titre redevient celui du sujet courant, **sans préfixe** —
et c'est une action explicite, pas un effet attendu : premier geste du
nouveau sujet, renommer le titre sans le marqueur. Ne pas compter sur un
renommage qui « viendra » (le renommage par ticket ne se déclenche pas hors
ticket) : un `✓` qui survit à un nouveau sujet ment sur le statut.

## Pourquoi

Le statut se lit à l'onglet : une session préfixée n'a plus de sujet en cours,
elle peut être rangée sans être ouverte. Le préfixe est un état, jamais un
intitulé — et il ne se pose qu'à la fin d'un sujet, pas avant.
