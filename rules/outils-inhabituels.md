---
description: "Documentation des outils inhabituels (fiches d'usage)"
default: true
---

# Documenter les outils inhabituels

L'agent connaît les outils du quotidien (git, recherche dans le code,
tests) : inutile de les documenter, seules comptent les orientations utiles
— où commencer, quoi inspecter avant de changer. En revanche, une commande
qu'on ne peut pas deviner (CLI interne, script maison, drush…) — options,
prérequis, effets de bord — se documente : sans cela, l'agent improvise des
invocations plausibles mais fausses.

Règles :

- **Fiche d'usage** — tout outil inhabituel dispose d'une fiche dans
  `agent/knowledge/project/` : à quoi il sert, quand l'utiliser, un exemple
  sûr à copier-coller, comment obtenir l'aide, et où il s'exécute (conteneur
  `app`, verrou de test, etc.).
- **Menu ou fiche** — une commande simple et routinière va dans le menu de
  validation du projet (`Makefile`) ; la fiche reste pour les « machines
  spéciales » qu'un bouton ne peut pas résumer.
- **Effets de bord** — avant d'utiliser une commande qui modifie des
  données, des fichiers ou un environnement (migration, import, synchronisation,
  nettoyage), lire la fiche ; en cas de doute, demander plutôt
  qu'expérimenter.
- **Maintenir** — quand l'outillage change, la fiche suit : mise à jour et
  élagage selon `entretien-guides.md`.

opencode-boilersuit documente ainsi ses propres commandes (`opencode-project-py`,
`webtest`…) ; chaque projet géré documente les siennes, dans son repo. Voir
`choix-outils.md` (quel outil utiliser) et `pourquoi.md` (garder la raison
des décisions).
