# Choix de l'outil / MCP

Utilise le bon outil dès le premier essai, sans essais infructueux :

- **Tickets, issues, MR, discussions GitLab** → MCP `gitlab`
- **Commande à exécuter dans le conteneur applicatif du projet (`app`)** →
  MCP `project-runner`. Ne pas utiliser `bash` pour cela : `bash` s'exécute
  dans le conteneur OpenCode, pas dans le conteneur applicatif.
- **Commande dans le conteneur OpenCode, fichiers du projet, git** →
  outils built-in (`bash`, lecture/écriture de fichiers)
- **Navigation web, tests d'interface, screenshots** → MCP `playwright`
- **Emails (lecture, recherche, envoi)** → MCP `thunderbird`
- **Recherche d'information web externe** → `webfetch` / `websearch`

Si un outil échoue, ne pas en essayer un autre au hasard : relis cette liste.
