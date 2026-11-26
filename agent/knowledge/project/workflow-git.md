# Workflow git du dépôt

> Première rédaction : 2026-11-12 (pratique observée sur l'historique du
> dépôt et confirmée en session). Mise à jour : 2026-11-18 — pas de
> remote sur le checkout du poste de dev. Mise à jour : 2026-11-26 —
> checkout partagé : le HEAD peut bouger sous une session en travail.

## En bref

Chaque session de développement travaille sur une branche
`feature/<sujet>` (ou `fix/<sujet>`), créée depuis `main` dans son
worktree. La livraison dans `main` se fait par un **commit de merge
explicite**. Découpage et contenu des commits sont validés par
l'utilisateur avant toute création (règle `commits.md`).

## En détail

- **Une session = une branche = un sujet**, nommée en minuscules avec
  des tirets (`feature/contexte-json-schema`, `fix/regles-chargees-agents-md`).
- **Base : `main`** (dernier sommet). La branche est créée dans le
  worktree de la session ; le répertoire principal reste sur `main`.
- **Livraison : `git merge --no-ff feature/<sujet>`** depuis le
  répertoire principal, message par défaut « Merge branch
  'feature/<sujet>' ». L'historique de `main` est ainsi composé de
  commits de merge — les contenus vivent sur les branches de feature.
- Le travail non committé d'autrui présent dans le répertoire principal
  n'est jamais touché par un merge qui ne le concerne pas.
- **Rien ne reste indexé sans commit** dans un checkout partagé par
  plusieurs sessions : qui commit emporte tout l'index, y compris ce que
  la session voisine y avait préparé (constaté le 2026-11-24 : des
  suppressions préparées pour un revert ont été commises dans un commit
  de documentation de l'autre session). Un travail préparé mais non
  validé reste dans l'arbre de travail ; l'index ne sert qu'au commit
  immédiat.
- **Une session voisine peut faire bouger le HEAD sous une session en
  travail** (constaté le 2026-11-25 : le checkout principal a changé de
  branche et avancé pendant une session, ses lectures sont devenues
  périmées et ses fichiers non committés ont suivi les bascules de
  branche). Ce n'est pas un cas à gérer : c'est le signe d'un écart au
  modèle ci-dessus. **Chaque session travaille dans son worktree** — les
  incidents des 2026-11-24 (index) et 2026-11-25 (HEAD) viennent de
  sessions travaillant dans le répertoire principal (précision
  utilisateur, 2026-11-26).
- **Pas de remote** sur le checkout du poste de dev (constaté
  2026-11-18) : la livraison s'arrête au merge local dans `main`, aucun
  push.
