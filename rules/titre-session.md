---
description: "Titre de session : marqueurs d'état (exécution en cours, attente utilisateur, interrompu, fin de sujet) posés par le plugin"
default: true
---

# Titre de session : marqueurs d'état

Le titre d'onglet dit, sans ouvrir la session, où en est la session : une
exécution en cours, une session qui attend l'utilisateur, un travail
interrompu, ou plus rien à reprendre. Ce statut est un **préfixe** posé
devant l'intitulé, un seul marqueur à la fois :

    <marqueur d'état> <intitulé en place>

- `▶ <intitulé>` — l'**exécution est en cours** : l'agent travaille ;
- `? <intitulé>` — la session **attend l'utilisateur** : tour terminé ou
  question posée — c'est à vous de jouer ;
- `✕ <intitulé>` — l'exécution a été **interrompue** (par l'utilisateur
  ou par l'agent) ;
- `✓ <intitulé>` — la session **n'a plus de sujet en cours**.

Sans préfixe, aucune exécution n'a encore eu lieu sur le sujet.

## Les marqueurs sont posés par le plugin

Le plugin `session-status-to-title` (plugin cœur, installé sur toute instance)
pose et retire les marqueurs **sur événements**, sans intervention de
l'agent — le marqueur suit le **cycle d'exécution** de la session, pas
ses outils :

- **`▶`** — posé quand une exécution commence, retiré à sa fin ;
- **`?`** — posé quand un tour se termine : la session attend
  l'utilisateur, **y compris les questions posées en prose** ; posé aussi
  à l'appel de l'outil `question`, retiré à sa réponse ;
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

Le statut se lit à l'onglet : « ▶ » dit que l'exécution tourne, « ? »
que c'est à vous de jouer (tour terminé ou question posée), « ✕ » qu'une
exécution a été coupée et attend d'être reprise, « ✓ » qu'il n'y a plus
de sujet en cours et que la session peut être rangée sans être ouverte ;
sans préfixe, aucune exécution n'a encore eu lieu sur le sujet. Gérés à
la main, ces marqueurs oubliaient de se poser ou se faisaient écraser
(l'agent les pose quand il y pense, l'auto-titre d'OpenCode les efface) :
posés par le plugin sur les événements du cycle d'exécution, ils sont
systématiques — le seul état sémantique, la fin de sujet, passe par le
skill `fin-session`, qui la formalise déjà.
