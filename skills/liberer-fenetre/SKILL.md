---
name: liberer-fenetre
description: Referme proprement une fenêtre de travail — remonte les changements non commités dans le worktree, restaure la branche de travail à l'état enregistré à l'ouverture et libère le verrou. À utiliser en fin de test, ou quand l'utilisateur demande de libérer, refermer ou de remonter le travail.
---

# Libération d'une fenêtre de travail

La libération rend la branche de travail libre et propre pour les autres
sessions. Voir `modules/project-runner/rules/worktrees.md` pour le modèle.

## Déroulé

1. **Récupérer le jeton** de la fenêtre (celui de `reserve`). S'il est
   perdu : `worktree status` pour identifier le détenteur.
2. **Remonter les fichiers non commités** dans le worktree (recréé en cas
   de swap) : la branche de travail « remonte » dans le worktree. Ne
   rien perdre : lister ce qui est remonté.
3. **Restaurer la branche de travail** : retour à la branche/SHA
   enregistrés à l'ouverture (`worktree restore <repo> --token <jeton>`).
4. **Libérer** : `worktree release <repo> --token <jeton>`.
   - Verrou périmé (> 30 min) : `restore`/`release` refusent le jeton ;
     passer par `worktree force <repo> --owner <session>` (toléré
     uniquement sur un verrou périmé), puis libérer.
5. **Vérifier l'état final** : branche de travail propre et à l'état
   initial ; le worktree est en place, ou supprimé s'il s'agit d'un lot
   livré (balayage de `release` — jamais le répertoire courant de la
   session, qui est alors conservé et signalé). Signaler toute anomalie.

## Rappels

- `restore` puis `release` sont **systématiques** en fin de fenêtre
  (fin de travail ou demande de l'utilisateur).
- Un commit déjà créé **n'est jamais défait de sa propre initiative** :
  proposer les options et attendre la décision.
- Si l'utilisateur a commité depuis l'IDE pendant la fenêtre, ces commits
  restent sur la branche de la feature : le signaler dans le compte rendu.
