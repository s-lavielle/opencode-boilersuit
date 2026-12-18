---
description: "Choix de l'outil / MCP (noyau)"
default: true
---

# Choix de l'outil / MCP

Utilise le bon outil dès le premier essai, sans essais infructueux :

- **Commande dans le conteneur OpenCode, fichiers du projet, git** →
  outils built-in (`bash`, lecture/écriture de fichiers)
- **Recherche d'information web externe** → `webfetch` / `websearch`

Le mapping des modules activés (MCP `zereight/mcp-gitlab`, `project-runner`,
`playwright`, `mailmini`, `mail-imap`, `thunderbird`…) complète cette
liste par leurs propres règles, chargées en même temps que le module.

Si un outil échoue, ne pas en essayer un autre au hasard : relis cette liste.

## Frugalité : moins d'appels, moins de relecture

Chaque appel LLM relit l'intégralité du contexte (instructions,
catalogues, historique) : le coût en tokens d'une session est linéaire en
**taille du contexte × nombre d'appels**. Un appel évité économise une
relecture complète du contexte.

- **Appels d'outils indépendants = même tour** : lectures, inspections et
  recherches qui ne se dépendent pas partent en parallèle — jamais une
  commande par tour.
- **Agréger plutôt qu'enchaîner** : une passe d'inspections groupées vaut
  mieux qu'une série d'allers-retours ; tirer l'utile d'un résultat
  volumineux plutôt que de le laisser s'accumuler dans l'historique.
- **Recherches web ciblées** : une requête précise plutôt qu'une
  interrogation large, `webfetch` d'une page identifiée plutôt que la
  page de résultats complète ; ne garder que ce qui sert.
