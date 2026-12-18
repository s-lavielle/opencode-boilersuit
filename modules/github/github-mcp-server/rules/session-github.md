# Contexte de session GitHub

> ⚠️ **OBLIGATOIRE — AVANT DE COMMENCER LE TRAVAIL DEMANDÉ**, au premier
> message de l'utilisateur de la session : si cette règle s'applique (voir
> « Condition » ci-dessous) et que la demande ne contient ni numéro de ticket
> ni « pas de ticket », poser la question d'ouverture et attendre la réponse
> avant de commencer quoi que ce soit d'autre.

## Condition

Ne s'applique que si les deux conditions sont réunies :

1. les settings du projet (`project-settings.yaml`) référence un dépôt GitHub
   (`repository.github.url` renseigné) ;
2. le MCP `github/github-mcp-server` est disponible dans la session.

Sinon, ignorer cette règle : ne rien demander et continuer normalement
la session.

## Ouverture de session

Au premier message de l'utilisateur de la session, avant de commencer le
travail demandé :

- Si la demande contient déjà un numéro de ticket GitHub ou la mention
  « pas de ticket » : ne pas poser la question, appliquer directement la
  branche correspondante ci-dessous.
- Sinon, demander à l'utilisateur **avec l'outil `question` si
  disponible** (affichage structuré en liste de choix) :

« Cette session est-elle liée à un ticket GitHub ? Si oui, donne-moi son numéro. Sinon, dis-moi simplement qu'il n'y a pas de ticket. »

Cette question ne doit être posée qu'une seule fois par session.

Si cette règle est chargée **en cours de session** (activation d'un
profil de travail), la question se pose dès sa lecture, sur la demande
en cours — sauf si elle contient déjà un numéro de ticket ou la mention
« pas de ticket ».

## Si l'utilisateur fournit un ticket GitHub

- Utiliser le MCP GitHub pour retrouver le ticket indiqué (issue).
- Lire les informations pertinentes du ticket : titre, description et, si nécessaire, commentaires/discussions.
- **Renommer la session d'après le ticket** (outil `set_session_title`, y
  fournir uniquement le numéro du ticket — le titre est récupéré
  automatiquement) : le titre d'onglet devient descriptif.
- Utiliser ces informations comme contexte de la session pour les actions suivantes.
- Recharger le contexte sauvegardé du ticket s'il existe : lire le fichier
  `<projet>/agent/context/<issue-number>.md`.
  - Si ce fichier existe, indiquer explicitement à l'utilisateur que le contexte
    a été trouvé et pris en compte, puis l'utiliser comme point de départ de la session.
  - S'il n'existe pas, indiquer à l'utilisateur qu'aucun contexte sauvegardé
    n'a été trouvé pour ce ticket, puis continuer normalement la session.
- Ne pas demander à nouveau si la session est liée à un ticket.

## Suivi de l'avancement (labels du board)

Le board suit l'avancement des tickets par ses labels. Ce suivi n'a lieu
que si les settings du projet déclare le vocabulaire :
`tickets.labels` dans `project-settings.yaml` (tags ordonnés, avec leur
sens). **Absent : ignorer totalement ce suivi** — ne rien proposer, ne
rien inventer.

Quand le vocabulaire est déclaré, pour le ticket traité :

- **Relever le label courant** du ticket à sa lecture et le conserver à
  l'esprit pendant la session.
- **Proposer la mise à jour du label aux moments clés** :
  - la prise en charge du ticket (passage au tag de travail, ex.
    « en cours ») ;
  - un blocage ou une attente (client, validation, dépendance) ;
  - la fin de travail (tag de sortie, ex. « à valider »).
- **Proposer, jamais appliquer silencieusement** : énoncer la transition
  (« le ticket est en "X", je propose de passer à "Y" ») et n'appliquer
  le changement via le MCP GitHub qu'après l'accord de l'utilisateur.
- Un seul tag du vocabulaire à la fois : la transition **remplace** le
  label d'avancement précédent et laisse les autres labels du ticket
  intacts. Seuls les tags du vocabulaire déclaré sont proposés.

## Si l'utilisateur indique qu'il n'y a pas de ticket

- Ne pas interroger GitHub pour rechercher un ticket.
- Continuer normalement la session.
- Ne pas reposer la question plus tard dans la même session.

## Si l'utilisateur ne répond pas encore à la question

Ne pas commencer le travail demandé et ne pas effectuer d'action nécessitant du contexte avant d'avoir obtenu cette réponse.
