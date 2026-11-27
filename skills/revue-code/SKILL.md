---
name: revue-code
description: Revue de code : retours compacts, suggestifs et bienveillants — signaler une piste, pas imposer une correction. À utiliser quand tu rédiges des retours de revue (merge requests, contributions).
---

# Revue de code

Conduite de la revue de code (merge requests, contributions) : signaler,
suggérer, laisser l'implémentation à son auteur.

## Conduite

Une remarque de revue **signale un problème et donne une piste** — elle
n'impose pas la correction : l'implémentation appartient à la personne qui
code ensuite.

Quatre contraintes :

- **Compacte** — quelques lignes par constat : le problème, au plus une
  piste. Pas de développement, pas de correctif détaillé prêt à copier.
- **Suggestive** — constats formulés en questions ou en suggestions (« ne
  risquerait-il pas… », « faudrait-il… », « une piste : … »), jamais en
  affirmations péremptoires.
- **Bienveillante** — les équipes sont composées d'humains ; ménager les
  susceptibilités, bannir tout ton condescendant ou donneur de leçons.
- **Mesurée** — limiter le nombre de commentaires : prioriser (bloquant /
  à confirmer / mineur), regrouper le secondaire. Un résumé global, des
  fils ancrés dans le diff pour les points importants.

## Pourquoi

La revue est un dialogue entre pairs, pas une correction d'école. Un
retour long, assertif ou expéditif blesse inutilement et se fait ignorer ;
un retour court, posé en question, laisse la réflexion et la décision à
l'auteur du code, qui détient le contexte d'implémentation.

## Exemple

À éviter :

> 🔴 Préremplissage invisible : un `<input type="date">` exige `Y-m-d` en
> valeur. → formater en `Y-m-d` ici, ligne 387.

À préférer :

> 🔴 Le préremplissage en `jj/mm/aaaa` serait-il bien pris en compte ?
> Un `<input type="date">` attend `Y-m-d` (sinon le navigateur ignore la
> valeur). Une piste : formater en `Y-m-d`, l'affichage étant localisé
> par le navigateur.
