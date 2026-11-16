---
name: fin-session
description: Clôture la demande en cours quand la session est achevée et qu'il n'y a plus rien à faire : confirme la fin à l'utilisateur, puis pose la question « autre demande », laissée ouverte comme marqueur de fin. À utiliser en fin de session, après le rapport de vérification et les éventuelles sauvegardes de contexte et de knowledge.
---

# Fin de session : question « autre demande »

## Quand l'invoquer

Quand la demande est achevée et qu'il n'y a plus rien à faire : le
parcours type de la session est intégralement **traité ou refusé** par
l'utilisateur — plan (optionnel), implémentation, commit, merge,
sauvegarde du contexte (optionnel), sauvegarde des knowledge (optionnel) —
et le rapport de vérification a été donné.

Tous ces points étant vus, et soit effectués soit refusés, rien ne reste
à faire : c'est le moment de poser la question.

Ne pas l'invoquer tant qu'un point du parcours reste en attente. Ne pas
s'en servir pour remplacer le rapport de vérification ni les skills
`sauve-context` / `maj-knowledge`.

## Action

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
  la même façon.
- **« Autre demande » sans texte** : demander quelle est la nouvelle
  demande.
- **Pas de réponse** : la question reste ouverte, c'est le marqueur de
  fin — ne rien relancer, ne rien entreprendre.
