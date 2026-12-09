---
description: "Clôture de session de développement : production commitée, poussée, branche synchronisée"
default: true
---

# Clôture de session de développement

Une session de développement qui a produit du code ne se déclare pas
terminée tant que sa production n'est pas **réglée** — trois conditions,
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

Point de contrôle, avant de déclarer la fin — et avant la checkmark
(règle `titre-session`) : `git status --short` sans production de session ;
commit présent sur la branche travaillée ; écart `HEAD` /
`origin/<branche>` vérifié quand `origin` existe. Le résultat est annoncé,
y compris ce qui n'a pas pu l'être (pas d'`origin`, canal de livraison
indisponible).

Le sort de la production est toujours tranché — réglée, ou refus explicite
de l'utilisateur qui l'assume. Jamais de clôture sur un oubli.

## Pourquoi

Un travail non commité à la clôture est un diff fantôme : invisible à la
reprise, perdu à la libération d'une fenêtre, absent de toute livraison —
et le titre de session ment sur son statut. Le push rend le travail
récupérable sans le worktree ; la synchronisation évite que la branche que
l'humain regarde ne soit en retard sur ce que la session a produit.
