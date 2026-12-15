---
description: "Clôture de session de développement : production commitée, poussée, branche synchronisée"
default: true
---

# Clôture de session de développement

Une session de développement qui a produit du code ne se déclare pas
terminée tant que sa production n'est pas **réglée** — cinq conditions,
vérifiées avant de clore :

- **Commit** — la production est commitée dans la branche travaillée
  (branche du lot dans son worktree ; sinon la branche déclarée). Jamais
  de commit sans validation du découpage et du contenu (règle `commits`) ;
  un refus explicite de commiter vaut décision.
- **Push** — quand `origin` existe, la branche est poussée (canal de
  livraison du projet, branche explicite — jamais de push nu). Un refus
  explicite vaut décision.
- **Synchronisation** — si la branche travaillée est la branche courante
  du clone principal (fenêtre ouverte, ou travail direct) : ce checkout
  inclut le dernier commit de la session et, quand `origin` existe,
  n'est pas en retard sur `origin/<branche>`.
- **Livraison** — le sort du lot est tranché **avec l'utilisateur**, qui
  décide si et où le merger : merge explicite dans la branche de travail
  (commit de merge, `workflow-git.md`), ou différé/abandonné sur sa
  décision. La cible est nommée avec sa provenance (règle
  `provenance-branches`). Jamais de clôture sur un lot oublié dans son
  worktree.
- **Propagation** — un lot livré n'est effectif sur l'instance qu'après
  sa resynchronisation (`boilersuit sync`, action humaine : copies de
  plugins, règles diffusées). La **demander à l'utilisateur** quand elle
  n'est pas faite ; un report explicite vaut décision. C'est l'oubli le
  plus courant : la correction est dans le dépôt mais les sessions
  continuent d'ancres comportements.

Point de contrôle, avant de déclarer la fin — et avant la fin de sujet
(« ✓ », posé par le plugin à `fin-session` — règle `titre-session`) : `git status --short` sans production de session ;
commit présent sur la branche travaillée ; écart `HEAD` /
`origin/<branche>` vérifié quand `origin` existe ; sort du lot tranché et
annoncé (mergé dans `<branche>`, ou différé/abandonné sur décision de
l'utilisateur) ; propagation faite ou demandée (resynchronisation de
l'instance). Le résultat est annoncé, y compris ce qui n'a pas pu l'être
(pas d'`origin`, canal de livraison indisponible).

Le sort de la production est toujours tranché — réglée, ou refus explicite
de l'utilisateur qui l'assume. Jamais de clôture sur un oubli.

## Pourquoi

Un travail non commité à la clôture est un diff fantôme : invisible à la
reprise, perdu à la libération d'une fenêtre, absent de toute livraison —
et le titre de session ment sur son statut. Un lot non mergé est une
livraison fantôme : le travail existe mais n'atteint jamais la branche
que l'humain regarde, et c'est un oubli de merge découvert trop tard ;
demander « si et où merger » force la décision au moment où elle se pose.
Le push rend le travail récupérable sans le worktree ; la synchronisation
évite que la branche que l'humain regarde ne soit en retard sur ce que la
session a produit. La propagation, elle, rend le travail **effectif** :
les plugins et les règles des instances sont des copies régénérées par la
synchro — sans elle, la correction est dans le dépôt mais les sessions
continuent d'ancres comportements (constat 2026-12-15 : un correctif
livré restait sans effet tant que la resynchronisation n'était pas
faite).
