---
name: consulter-etat
description: Donne l'état du travail en cours — verrou d'essai (détenteur, jeton, péremption), fenêtre ouverte ou non, branche de travail (branche, SHA, propreté), worktrees et leur branche. À utiliser quand l'utilisateur demande où en est le travail, qui détient le verrou, ou quel est l'état des worktrees.
---

# Consultation de l'état du travail

Lecture seule — aucune modification, aucun verrou requis. Toujours utile
avant `ouvrir-fenetre` ou `liberer-fenetre` en cas de doute.

## Déroulé

1. **Verrou et fenêtre** : `opencode-project-py worktree status <repo>` (ou
   `webtest status`) — détenteur, ancienneté (péremption 30 min), mode
   d'activation, éventuellement le worktree servi.
2. **Branche de travail** : branche courante, SHA, propreté
   (`git -C <projet> branch --show-current`, `git log --oneline -1`,
   `git status --short`).
3. **Worktrees** : `git worktree list` (+ `opencode-project-py worktree list
   <repo>`) — chaque worktree, sa branche, son HEAD. Noter les **lots
   livrés** signalés : supprimables via `worktree close <repo> <nom>` ou
   `worktree prune <repo>` (jamais le worktree courant de la session).
4. **Synthèse courte** : où en est le travail, qui occupe la branche de
   travail, et la prochaine action naturelle (ouvrir / libérer / rien).

## Rappels

- Ne jamais rien modifier : cette consultation est strictement en lecture.
- Si un verrou est PÉRIMÉ, le signaler — `force` est toléré sur un verrou
  périmé uniquement.
