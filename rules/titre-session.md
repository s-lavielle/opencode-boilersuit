---
description: "Titre de session : marqueurs d'état (en cours, interaction attendue, interrompu, fin de sujet) posés par le plugin"
default: true
---

# Titre de session : marqueurs d'état

Le titre d'onglet dit, sans ouvrir la session, où en est la session : un
travail en cours, une interaction attendue de l'utilisateur, un travail
interrompu, ou plus rien à reprendre. Ce statut est un **préfixe** posé
devant l'intitulé, un seul marqueur à la fois :

    <marqueur d'état> <intitulé en place>

- `▶ <intitulé>` — le **travail est en cours** ;
- `? <intitulé>` — une **interaction est attendue** de l'utilisateur ;
- `✕ <intitulé>` — l'exécution a été **interrompue** (par l'utilisateur
  ou par l'agent) ;
- `✓ <intitulé>` — la session **n'a plus de sujet en cours**.

Sans préfixe, aucun travail n'est lancé sur le sujet.

## Les marqueurs sont posés par le plugin

Le plugin `session-status-to-title` (plugin cœur, installé sur toute instance)
pose et retire les marqueurs **sur événements**, sans intervention de
l'agent :

- **`▶`** — posé au premier outil de travail après un prompt (shell,
  fichiers, MCP, sous-agents…) ;
- **`?`** — posé à l'appel de l'outil `question`, retiré à sa réponse :
  le titre revient au marqueur précédent ;
- **`✕`** — posé quand une exécution est interrompue (cause
  quelconque — utilisateur ou agent) ; retiré à la reprise (le travail
  repart en `▶`, un nouveau prompt retire le préfixe en gardant
  l'intitulé) ;
- **`✓`** — posé à l'invocation du skill `fin-session` (par l'outil
  `skill` ou par l'API) ; il **tient jusqu'au prochain sujet** : les
  opérations de clôture qui suivent (vérifications, contrôles) ne le
  retirent pas ;
- **nouveau sujet** — un prompt utilisateur qui suit `✓` retire le
  préfixe (marqueur et intitulé repartent du nouveau sujet).

L'agent n'a donc **rien à faire** pour les marqueurs : ni les poser, ni
les tenir, ni les retirer. Ne pas essayer de les gérer à la main pendant
le travail.

## L'intitulé reste le vôtre

L'intitulé (le sujet) se compose là où il est pris en charge : titre du
ticket (`set_session_title`), auto-titre d'OpenCode, ou renommage manuel
(`opencode.session_rename`). Un renommage manuel tient l'intitulé : le
marqueur courant est préservé, quel que soit le texte écrit. Deux cas
particuliers :

- un renommage manuel **qui porte un marqueur** (`▶ …`, `? …`, `✕ …`,
  `✓ …`) change aussi d'état — c'est le recours de la clôture hors skill
  (`fin-session` non joué : « la session est terminée » pose `✓ …` à la
  main) ;
- l'auto-titre d'OpenCode n'écrase jamais un marqueur : son texte devient
  le nouvel intitulé, le marqueur reste.

## Pourquoi

Le statut se lit à l'onglet : « ▶ » dit que le travail poursuit, « ? »
que la session attend une réponse, « ✕ » qu'une exécution a été coupée
et attend d'être reprise, « ✓ » qu'elle n'a plus de sujet en cours et
peut être rangée sans être ouverte ; sans préfixe, le sujet n'a pas
encore lancé de travail. Gérés à la main, ces marqueurs oubliaient de se
poser ou se faisaient écraser (l'agent les pose quand il y pense,
l'auto-titre d'OpenCode les efface) : posés par le plugin sur événements,
ils sont systématiques — le seul état sémantique, la fin de sujet, passe
par le skill `fin-session`, qui la formalise déjà.
