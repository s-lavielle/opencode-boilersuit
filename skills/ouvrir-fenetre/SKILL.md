---
name: ouvrir-fenetre
description: Ouvre une fenêtre de travail — réserve le verrou et rapatrie le worktree dans la branche de travail, pour visualiser le code dans l'IDE ou le tester dans le navigateur. À utiliser quand l'utilisateur veut tester, visualiser, « rapatrier » ou « récupérer » le travail en cours dans la branche de travail.
---

# Ouverture d'une fenêtre de travail

Pendant la fenêtre, la branche de travail **devient le lieu de travail** :
édition, commits sur la branche de la feature, tests navigateur,
visibilité IDE. Les autres worktrees attendent la libération. Voir
`modules/project-runner/rules/worktrees.md` pour le modèle.

## Déroulé

1. **Prérequis** : branche de travail connue et confirmée — sinon jouer
   d'abord `demarrer-session`.
2. **Vérifier le verrou** (`opencode-project-py worktree status <repo>` ou
   `webtest status`) :
   - `OCCUPÉ par X` : attendre, ou s'arrêter en signalant que le verrou
     est détenu par un autre agent. Ne jamais voler un verrou actif ;
   - `Libre` : continuer.
3. **Réserver** : `opencode-project-py worktree reserve <repo> --owner
   <session>` (ou `webtest reserve`). **Conserver précieusement le jeton**
   — exigé par toutes les commandes suivantes. Le verrou mémorise la
   branche/SHA d'origine : c'est l'état restauré à la libération.
4. **Rapatrier le worktree dans la branche de travail** :
   - forme cible (swap) : contenu du worktree — commits et fichiers
     modifiés — descend dans la branche de travail, worktree supprimé ;
   - transition (outillage actuel) : code commité via
     `worktree activate` (committer avant), et fichiers non commités
     rapportés explicitement (ex. `git diff` depuis le worktree, appliqué
     dans la branche de travail).
5. **Compte rendu** : ce qui est visible dans la branche de travail,
   l'owner du verrou, le jeton, et la procédure de libération
   (`liberer-fenetre`). Mentionner la péremption du verrou (30 min).

## Rappels

- Tout travail pendant la fenêtre se fait **dans la branche de travail** ;
  le worktree n'est plus le lieu d'édition.
- Les commits de la fenêtre atterrissent sur la branche de la feature.
- Changer de branche de travail = fermer la fenêtre et en rouvrir une autre.
