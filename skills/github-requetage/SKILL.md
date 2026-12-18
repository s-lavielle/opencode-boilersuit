---
name: github-requetage
description: GitHub Projects et requêtage — IDs de champs, filtres list_project_items, syntaxe des qualifiers, pagination. À charger quand tu pilotes les Projects GitHub ou que tu construis une requête de recherche complexe (search_*, list_project_items).
---

# GitHub Projects — pilotage et requêtage

Fiche d'usage des outils **Projects** du MCP `github/github-mcp-server` et de la **syntaxe
de requêtage** (Projects comme `search_*`). C'est le détail sorti du
contexte courant : le guide condensé du module (`guide-mcp.md`) renvoie
ici.

## Workflow Projects

1. `list_project_fields` — récupérer les IDs de champs ;
2. `list_project_items` — avec pagination ;
3. mises à jour optionnelles.

**Cycle de vie** : `create_project` (utilisateur ou organisation, exige
`owner_type` et `title`) renvoie id, number, title, url — passer ensuite
`project_number` aux outils de projet.

**Vues** : `list_project_views` / `get_project_view` pour inspecter ;
`create_project_view`, `update_project_view`, `delete_project_view` pour
le nom, la disposition et le filtrage ; `visible_fields` seulement à la
création (indisponible pour les vues roadmap).

**Itérations** : `create_iteration_field` (ex. « Sprint ») — requis :
`field_name`, `iteration_duration` (jours), `start_date` (AAAA-MM-JJ).
Ne passer `iterations` que si les durées varient, avec des pauses ou des
titres ; sinon l'omettre et GitHub crée trois itérations par défaut de
`iteration_duration` jours à partir de `start_date`.

**Mises à jour de statut** : `list_project_status_updates` (les plus
récentes d'abord) ; `get_project_status_update` et
`create_project_status_update` par nœud ou projet.

## Règles de champs

- `list_project_fields` d'abord : ne jamais deviner d'IDs de champs.
- Utiliser les noms **exacts** renvoyés (insensible à la casse) — ne pas
  en inventer.
- Les synonymes d'itération (`sprint`, `cycle`) ne valent que si le champ
  existe : mapper sur le nom réel (ex. `sprint:@current`).
- Ne filtrer que sur des champs existants et pertinents.

## Pagination (obligatoire)

- Boucler tant que `pageInfo.hasNextPage` — `after=pageInfo.nextCursor`.
- Garder `query`, `fields`, `per_page` **identiques** à chaque page.
- `before=pageInfo.prevCursor` seulement pour revenir en arrière.
- Compter les éléments du tableau `items` — jamais les objets de champ ou
  le contenu.
- Réponses : `summary` **seulement** si l'utilisateur dit « analyze »,
  « summarize », « report », « overview », « insights » ; les verbes
  de liste (« list », « show », « get », « fetch ») demandent
  énumération + total.
- Auto-contrôle avant de rendre : pagination complète, bons IDs, champs
  valides, summary seulement si demandé. Rendre les données **complètes**
  ou dire ce qui manque (pages non lues…).

## Requêtage `list_project_items`

La chaîne de requête suit la syntaxe de recherche GitHub. Elle doit
**refléter l'intention**, avec un type explicite quand il se dégage :

| Intention | Filtre |
|---|---|
| « open issues » | `state:open is:issue` |
| « merged PRs » | `state:merged is:pr` |
| « mis à jour cette semaine » | `updated:>@today-7d` |
| « sans filtre (tout) » | `(préciser si besoin)` |
| « P1 ouverts » | `state:open priority:p1` |
| « ouverts assignés à moi » | `is:issue state:open assignee:@me` |

### Heuristiques de construction

a. Extraire le type : issues → `is:issue` ; PRs / pull requests → `is:pr` ;
   tasks/tickets → `is:issue` (demander en cas de doute).
b. Temporel : « cette semaine » → `updated:>@today-7d` ; plages
   `updated:<@today-30d`, `points:1..3`.
c. Négations : préfixe `-` (`-label:wontfix`).
d. Priorité : `priority:p1` / `priority:high` selon le champ présent.
e. Labels : toujours des **jokers** (`label:*bug*`) — casse, emojis et
   préfixes varient d'un dépôt à l'autre.
f. Milestones : idem (`milestone:*v1.0*`).

### Syntaxe

- **ET** : espaces (`label:bug priority:p1`).
- **OU** : virgule dans un qualificatif (`label:bug,critical`).
- **SAUF** : `-` en tête (`-label:wontfix`).
- Noms de champs multi-mots : trait d'union (`team-name:"Backend Team"`,
  `parent-issue:"org/repo#123"`).
- Valeurs multi-mots : guillemets (`status:"In Review"`).
- Jokers : `title:*crash*`, `label:bug*`.
- Assignation : `assignee:@me | assignee:nom | no:assignee`.

### Glossaire des qualifiers

`is:issue | is:pr | state:open|closed|merged | assignee:@me|nom |
label:NAME | status:VALUE | priority:p1|high | sprint-name:@current |
team-name:"Backend Team" | parent-issue:"org/repo#123" |
updated:>@today-7d | title:*text* | -label:wontfix | label:bug,critical |
no:assignee | has:label`

### Jamais

- Deviner des IDs de champs : `list_project_fields` d'abord.
- Oublier le paramètre `fields` sur les pages suivantes quand des valeurs
  de champ sont attendues.
