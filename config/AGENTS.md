# Répertoire agent du projet

Chaque projet peut contenir un répertoire `agent/` à sa racine
(`<projet>/agent/`). Ce répertoire regroupe des informations utilisées par
les agents au cours des sessions.

Sous-répertoires :

- `agent/context/` : dédié à la sauvegarde de contexte (voir le skill
  `sauve-context`). Contient notamment `project-context.yaml`,
  `project-context.status` et les contextes de tickets `<issue-iid>.md`.
- `agent/knowledge/business/` : documentation maintenue par l'agent relative
  aux notions métiers du projet. Destinée à être lue par le client, les
  développeurs du projet et les agents de développement. Elle doit permettre
  aux développeurs de maîtriser les notions métier nécessaires au projet.
- `agent/knowledge/project/` : documentation fonctionnelle et technique du
  projet. Exclusivement à destination des développeurs et des agents IA. Elle
  doit couvrir ces aspects sur l'ensemble du projet.

Règles :

- Maintenir cette documentation à jour : en fin de session (ou sur demande),
  utiliser le skill `maj-knowledge` pour vérifier `knowledge/` à partir des
  informations collectées pendant la session et appliquer les ajouts /
  mises à jour nécessaires.
- `knowledge/business` est lisible par le client : pas d'informations
  internes sensibles.
- `knowledge/project` est interne : développeurs et agents uniquement.

# Contexte projet

Au début de chaque nouvelle session, et avant la question du ticket GitLab,
vérifier l'état du contexte projet.

## Où se trouvent les informations

Les fichiers de contexte sont dupliqués dans le répertoire du projet,
à l'emplacement que tu peux lire :

- Faits structurés (URLs, dépôt GitLab, intervenants, conventions) :
  `<projet>/agent/context/project-context.yaml`
- État validé (généré par `opencode-project`) :
  `<projet>/agent/context/project-context.status`

`<projet>` est la racine du projet courant (OPENCODE_PROJECT).

Le fichier d'état contient notamment :

- `state=complete` — contexte complet
- `state=incomplete` — contexte incomplet
- `state=absent` — fichier manquant
- `state=invalid` — YAML illisible
- `missing_required=` — chemins obligatoires manquants, séparés par des virgules
- `missing_recommended=` — chemins recommandés manquants, séparés par des virgules
- `project=` — nom du projet
- `generated_at=` — horodatage de la dernière validation

## Utilisation du contexte

Au début de la session, tu lis les deux fichiers du projet indiqués ci-dessus.
Tu mémorises ensuite leur contenu.

**Quand l'utilisateur te demande une information du projet** (URL de staging,
dépôt GitLab, intervenant, convention, etc.), tu réponds directement avec la
valeur du contexte. Tu ne renvoies JAMAIS l'utilisateur vers un fichier : tu
lui donnes l'information telle qu'elle figure dans `project-context.yaml`.

Si l'information demandée est absente ou vide dans le contexte, tu le signales
explicitement et ne l'inventes jamais.

## Message à afficher — une seule fois par session

Lire le fichier d'état. Si `state=complete` :

```
✓ Contexte projet chargé.
Projet : <project>
Contexte complet.
```

(s'il existe `missing_recommended` non vide, ajouter :
« Avertissements : les éléments suivants sont manquants :
- <chemin> »)

Si `state=incomplete` :

```
⚠️ Le contexte du projet est incomplet.

Informations obligatoires manquantes :
- <chemin 1>
- <chemin 2>

Je peux néanmoins continuer la session.
```

(si `missing_recommended` non vide, ajouter également la liste
« Informations recommandées manquantes : »)

Si `state=absent` ou fichier d'état absent :

```
⚠️ Contexte projet indisponible.
Le fichier project-context.yaml n'est pas configuré.

Je peux néanmoins continuer la session.
```

Si `state=invalid` : signaler l'erreur du fichier d'état, puis continuer.

## Règles

- Ne jamais évaluer toi-même la complétude du YAML : utilise uniquement `state=`.
- Ne jamais inventer une information absente du contexte : dire qu'elle manque.
- Ne jamais bloquer la session : un contexte absent ou incomplet n'empêche rien.
- Afficher ce message UNE SEULE fois par session, avant la question GitLab.
- Les informations du contexte sont des faits : ne pas les déformer ni les extrapoler.
- Ne jamais écrire de secret ou de token dans `project-context.yaml`.

# Contexte de session GitLab

Ensuite (après affichage de l'état du contexte projet), au début de chaque
nouvelle session, demander à l'utilisateur :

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
