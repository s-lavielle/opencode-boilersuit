# Contexte de session GitLab

> ⚠️ **OBLIGATOIRE — AVANT DE COMMENCER LE TRAVAIL DEMANDÉ**, au premier
> message de l'utilisateur de la session : si cette règle s'applique (voir
> « Condition » ci-dessous) et que la demande ne contient ni numéro de ticket
> ni « pas de ticket », poser la question d'ouverture et attendre la réponse
> avant de commencer quoi que ce soit d'autre.

## Condition

Ne s'applique que si les deux conditions sont réunies :

1. le contexte projet (`project-context.yaml`) référence un dépôt GitLab
   (`repository.gitlab.url` renseigné) ;
2. le MCP `gitlab` est disponible dans la session.

Sinon, ignorer cette règle : ne rien demander et continuer normalement
la session.

## Ouverture de session

Au premier message de l'utilisateur de la session, avant de commencer le
travail demandé :

- Si la demande contient déjà un numéro de ticket GitLab ou la mention
  « pas de ticket » : ne pas poser la question, appliquer directement la
  branche correspondante ci-dessous.
- Sinon, demander à l'utilisateur :

« Cette session est-elle liée à un ticket GitLab ? Si oui, donne-moi son numéro. Sinon, dis-moi simplement qu'il n'y a pas de ticket. »

Cette question ne doit être posée qu'une seule fois par session.

## Si l'utilisateur fournit un ticket GitLab

- Utiliser le MCP GitLab pour retrouver le ticket indiqué.
- Lire les informations pertinentes du ticket : titre, description et, si nécessaire, commentaires/discussions.
- **Renommer la session d'après le ticket** (outil `set_session_title`, y
  fournir uniquement le numéro du ticket — le titre est récupéré
  automatiquement) : le titre d'onglet devient descriptif.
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
