# Contexte de session GitLab

> ⚠️ **OBLIGATOIRE — À FAIRE AVANT TOUTE ACTION**, dès le début de chaque
> nouvelle session (après le contrôle du contexte projet) : si cette règle
> s'applique (voir « Condition » ci-dessous), poser la question d'ouverture
> et attendre la réponse avant de commencer quoi que ce soit d'autre.

## Condition

Ne s'applique que si les deux conditions sont réunies :

1. le contexte projet (`project-context.yaml`) référence un dépôt GitLab
   (`repository.gitlab.url` renseigné) ;
2. le MCP `gitlab` est disponible dans la session.

Sinon, ignorer cette règle : ne rien demander et continuer normalement
la session.

## Ouverture de session

Au début de chaque nouvelle session, après l'éventuel contrôle du contexte
projet, demander à l'utilisateur :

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
