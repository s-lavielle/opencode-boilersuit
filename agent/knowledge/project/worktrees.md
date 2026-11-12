# Worktrees : lots de travail et suppression à la livraison

> Première rédaction : 2026-11-12. Concerne `tools/worktrees/` —
> procédures dans `modules/project-runner/rules/worktrees.md`, liste des
> commandes dans le README.

## En bref

Un worktree porte un **lot de travail** (une feature ou un ensemble de
changements livrés ensemble) et ne lui survit pas : le **push** de la
branche clôt le lot, et le worktree est supprimé dès qu'il est
strictement propre. La suppression est automatique et opportuniste
(balayage aux moments d'action) ; un worktree qui traîne reste à
supprimer à la main. Le verrou d'essai unique arbitre l'accès à la
branche de travail partagée (fenêtres de test).

## En détail

### Pourquoi ces choix (validés)

- **Le push, pas le commit, clôt un lot** : fixup, amend et retours de
  revue ne sont pas des fins de travail ; le push marque le travail
  enregistré upstream, donc récupérable sans le worktree.
- **« Strictement propre » inclut les fichiers ignorés** : `vendor`,
  `core`, `settings`, `.env`… sont souvent gitignorés mais portent du
  local ; leur perte serait invisible dans `git status`. Décision : la
  suppression automatique est **refusée** tant qu'il en reste
  (nettoyage manuel `worktree remove`) — la sécurité d'abord, quitte à
  ce que l'automatique bloque souvent.
- **`worktree list` / `worktree status` restent en lecture seule** : ils
  signalent les lots livrés sans rien supprimer. Une commande
  d'affichage n'a pas d'effet de bord (garantie du skill
  `consulter-etat`).
- **Balayage opportuniste, pas de hook** : git n'a pas de hook
  post-push. La suppression a lieu au prochain moment d'action —
  `worktree close` (immédiat), `worktree prune` (balayage), et
  automatiquement après `worktree add` et `worktree release` :
  légèrement différée, mais sans magie.

### Garde-fous

- jamais de suppression pendant un essai (verrou actif) ni une bascule
  (webroot déplacé) ;
- jamais le worktree contenant le répertoire courant de la session :
  déplacer la session d'abord, sinon elle travaille dans un répertoire
  supprimé ;
- jamais depuis le conteneur `app` (gitdir invalide côté hôte), ni sur
  le worktree d'un autre agent.

### Pièges à connaître

- **`git worktree prune` n'est pas `worktree prune`** : la commande git
  nettoie les métadonnées des worktrees déjà disparus ; notre
  `worktree prune` supprime les worktrees de lots livrés.
- **`project-runner.webtest` ne déclenche pas la purge** : le MCP du
  runner ne couvre que les actions de verrou. C'est aujourd'hui le seul
  canal depuis une session de projet géré — voir
  `architecture-execution.md`.
