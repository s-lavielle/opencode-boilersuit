---
name: fin-session
description: Clôture la demande en cours quand la session est achevée et qu'il n'y a plus rien à faire : marque la fin de sujet dans le titre (checkmark), propose d'abord les sauvegardes de session en attente (contexte, knowledge) quand les skills sont disponibles, puis confirme la fin à l'utilisateur et pose la question « autre demande », laissée ouverte comme marqueur de fin.
---

# Fin de session : sauvegardes puis question « autre demande »

## Quand l'invoquer

Quand la demande est achevée et qu'il n'y a plus rien à faire : le
parcours type de la session est intégralement **traité ou refusé** par
l'utilisateur — plan (optionnel), implémentation, commit, merge —
et le rapport de vérification a été donné.

Tous ces points étant vus, et soit effectués soit refusés, rien ne reste
à faire : c'est le moment de clore.

Ne pas l'invoquer tant qu'un point du parcours reste en attente. Ne pas
s'en servir pour remplacer le rapport de vérification. Les skills
`sauve-context` / `maj-knowledge` ne s'exécutent pas d'eux-mêmes ici :
ils sont **proposés** à l'utilisateur (étape 1), jamais supposés acquis.

## Étape 0 — Checkmark du titre

Dès l'entrée dans ce skill, avant l'étape 1 : poser la checkmark « ✓ » du
titre — `opencode.session_rename` (marqueur, cas particuliers et retrait :
règle `titre-session.md`). Quelle que soit la suite (sauvegardes, question
« autre demande », absence de réponse), le statut de l'onglet est déjà juste.

## Étape 1 — Sauvegardes en attente

Avant la question de fin, proposer les sauvegardes de session encore en
attente. Une sauvegarde est **en attente** si les deux conditions tiennent :

- son skill est **disponible** dans la session : `sauve-context` (contexte
  de session) et/ou `maj-knowledge` (knowledge du projet) ;
- elle n'a **ni été faite ni refusée** depuis le début de la session —
  après une nouvelle demande, une sauvegarde antérieure ne couvre plus le
  travail nouveau : elle redevient en attente.

Pour `sauve-context`, n'ajouter la proposition que si un ticket GitLab est
identifié pour la session : sans ticket, le skill est inapplicable.

S'il n'y a rien à proposer (aucun skill disponible, ou tout déjà fait ou
refusé), passer directement à l'étape 2.

Sinon, appeler l'outil `question` avec **une question par sauvegarde
proposée**, chacune avec les choix « Oui » et « Non » :

- « La demande est achevée. Voulez-vous sauvegarder le contexte de la
  session (skill `sauve-context`) ? » ;
- « La demande est achevée. Voulez-vous mettre à jour la knowledge du
  projet (skill `maj-knowledge`) ? »

Pour chaque « Oui », exécuter le skill correspondant dans la foulée.
Un « Non » vaut refus : ne plus re-proposer cette sauvegarde de la session.
Pas de réponse : ne rien relancer, ne rien entreprendre — la question reste
ouverte et sert de marqueur de fin (ne pas passer à l'étape 2).

## Étape 2 — Question « autre demande »

Appeler l'outil `question` avec une seule question :

- **question** : « La session semble terminée. Avez-vous une autre
  demande ? » ;
- **un seul choix** : « Autre demande » — la zone de saisie libre sert à
  décrire la nouvelle demande, en lien avec cette session.

Après l'appel, ne rien faire de plus : la question reste ouverte et sert
elle-même de marqueur de fin de session.

## Ensuite

- **Nouvelle demande saisie** (zone libre) : la traiter dans le cadre de
  cette session, puis refaire ce skill à l'issue — le cycle se referme de
  la même façon, l'étape 1 re-proposant les sauvegardes redevenues en
  attente.
- **« Autre demande » sans texte** : demander quelle est la nouvelle
  demande.
- **Pas de réponse** : la question reste ouverte, c'est le marqueur de
  fin — ne rien relancer, ne rien entreprendre.
