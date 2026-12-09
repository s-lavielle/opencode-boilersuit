---
description: "Provenance des branches (main(local), main(origin))"
default: true
bundle: true
---

# Provenance des branches

`main` nu n'a pas de sens : la branche du clone et la ref distante
portent le même nom mais pointent rarement sur le même commit. Toute
branche nommée l'est **avec sa provenance** : `main(local)`,
`main(origin)`.

- **Notation** — `<branche>(local)` pour le clone de travail,
  `<branche>(origin)` pour le dépôt distant. Jamais de nom nu dans une
  proposition, une confirmation ou un compte rendu.
- **Commandes git** — les refs gardent leur syntaxe (`main`,
  `origin/main`) : la notation sert à parler, la ref sert à exécuter.
- **Moments qui engagent** — choix d'une base (branche de travail,
  `worktree add --base`, merge, push, restauration) : la provenance est
  dite, et l'écart local/distant se vérifie (`git rev-parse
  main origin/main`) quand le résultat en dépend.
- **Ambiguïté = question** — si la demande ne dit pas de quelle
  provenance il s'agit, demander : jamais deviner, jamais supposer
  `main(local)` identique à `main(origin)`.

## Pourquoi

Des sessions sont parties de `main(local)` alors que l'utilisateur
visait `main(origin)` : du travail fabriqué sur une base périmée,
invisible tant que la provenance n'est pas nommée. La notation empêche
de nommer une branche sans trancher d'où elle vient.
