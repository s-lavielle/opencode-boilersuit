# Contexte de session GitLab

Au début de chaque nouvelle session, avant toute autre action, demander à l'utilisateur :

« Cette session est-elle liée à un ticket GitLab ? Si oui, donne-moi son numéro. Sinon, dis-moi simplement qu'il n'y a pas de ticket. »

Cette question ne doit être posée qu'une seule fois au début de la session.

## Si l'utilisateur fournit un ticket GitLab

- Utiliser le MCP GitLab pour retrouver le ticket indiqué.
- Lire les informations pertinentes du ticket : titre, description et, si nécessaire, commentaires/discussions.
- Utiliser ces informations comme contexte de la session pour les actions suivantes.
- Recharger le contexte sauvegardé du ticket s'il existe : lire le fichier
  `<projet>/agent/context/<issue-iid>.md`.
  - Si ce fichier existe, indiquer explicitement à l'utilisateur que le contexte
    a été trouvé et pris en compte, puis l'utiliser comme point de départ de la session.
  - S'il n'existe pas, indiquer à l'utilisateur qu'aucun contexte sauvegardé
    n'a été trouvé pour ce ticket, puis continuer normalement la session.
- Ne pas demander à nouveau si la session est liée à un ticket.

## Si l'utilisateur indique qu'il n'y a pas de ticket

- Ne pas interroger GitLab pour rechercher un ticket.
- Continuer normalement la session.
- Ne pas reposer la question plus tard dans la même session.

## Si l'utilisateur ne répond pas encore à la question

Ne pas commencer le travail demandé et ne pas effectuer d'action nécessitant du contexte avant d'avoir obtenu cette réponse.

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
