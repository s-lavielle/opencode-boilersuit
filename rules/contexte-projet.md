---
description: "Contexte projet (project-context.yaml)"
default: true
bundle: true
---

# Contexte projet

Au début de chaque nouvelle session, vérifier l'état du contexte projet,
en tout début de session (avant toute autre question d'ouverture).

## Où se trouvent les informations

Les fichiers de contexte sont dupliqués dans le répertoire du projet,
à l'emplacement que tu peux lire :

- Faits structurés (URLs, dépôt GitLab, intervenants, conventions) :
  `<projet>/agent/context/project-context.yaml`
- État validé (généré par `opencode-project-py`) :
  `<projet>/agent/context/project-context.status`

`<projet>` est la racine du projet courant (OPENCODE_PROJECT).

Le fichier d'état contient notamment :

- `state=complete` — contexte complet
- `state=incomplete` — contexte incomplet
- `state=absent` — fichier manquant
- `state=invalid` — YAML illisible ou violation de schéma (type, format,
  propriété inconnue, structure)
- `missing_required=` — chemins obligatoires manquants, séparés par des virgules
- `missing_recommended=` — chemins recommandés manquants, séparés par des virgules
- `errors=` — violations de schéma (`chemin : message`, séparées par ` ; `)
- `warnings=` — sections présentes mais **non validées** (`chemin : message`,
  séparées par ` ; `) : fragment de schéma inactif
- `fragments=` — fragments de schéma actifs, séparés par des virgules
- `project=` — nom du projet
- `generated_at=` — horodatage de la dernière validation

La validation ne porte que sur les **fragments de schéma actifs**
(découpage modulaire du schéma, voir README « Fragments de schéma ») :
une section remplie alors que son fragment est inactif est tolérée dans
`project-context.yaml`, **non validée**, et listée dans `warnings=`. Les
données restent lisibles : tu peux les citer, en signalant qu'elles ne
sont pas validées.

## Utilisation du contexte

Au début de la session, tu lis les deux fichiers du projet indiqués ci-dessus.
Tu mémorises ensuite leur contenu.

**Quand l'utilisateur te demande une information du projet** (URL de staging,
dépôt GitLab, intervenant, convention, etc.), tu réponds directement avec la
valeur du contexte, telle qu'elle figure dans `project-context.yaml` : le but
est qu'il obtienne l'information sans ouvrir un fichier.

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

(s'il existe `warnings=` non vide, ajouter :
« Sections présentes mais non validées (fragment inactif) :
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

Si `state=invalid` : signaler les erreurs listées dans le fichier d'état
(`errors=`), puis continuer. Le détail complet est donné par
`./opencode-project-py validate-context <projet>`.

## Règles

- Ne jamais évaluer toi-même la complétude du YAML : utilise uniquement `state=`.
- Ne jamais inventer une information absente du contexte : dire qu'elle manque.
- Ne jamais bloquer la session : un contexte absent ou incomplet n'empêche rien.
- Afficher ce message UNE SEULE fois par session, en tête de session.
- Les informations du contexte sont des faits : ne pas les déformer ni les extrapoler.
- Ne jamais écrire de secret ou de token dans `project-context.yaml`.
