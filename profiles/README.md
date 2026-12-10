# Profils textuels — source des profils de session

Ce répertoire porte les **profils textuels** : un Markdown par profil,
rédigé pour être lu, qui décrit le profil et sa charge. C'est la
**source de vérité** des profils de session. Le catalogue
`profiles.yaml` (racine du dépôt) en est **généré** par l'agent —
skill `generer-profils` — et ne s'édite jamais à la main.

Pourquoi des textes : un profil se comprend d'abord par son intention
(pour quel travail, quel contexte) ; le YAML n'en est qu'une forme
machines. Écrire le profil en prose laisse l'agent **composer** le YAML
et **demander** quand un asset est douteux, au lieu de figer une liste
sans explication.

## Format d'un profil

Un fichier `profiles/<nom-du-profil>.md`, **sans frontmatter**. Le nom
du fichier est la clé du profil dans `profiles.yaml`. Sections :

### `# <nom-du-profil>`

Le nom du profil, identique au nom de fichier (sans l'extension).

### Paragraphe de description

Une à deux phrases, juste sous le titre : ce qu'est le profil et pour
quel travail. Ce paragraphe est repris **tel quel** dans la clé
`description` du YAML (affichée dans la question d'ouverture de
session).

### `## Quand l'utiliser`

Prose libre : le type de travail, les moments où choisir ce profil.
Documentation pure — rien n'en est repris dans le YAML.

### `## Contexte chargé`

Ce que la session charge avec le profil. Listes à puces, une ligne par
famille, clé YAML correspondante entre parenthèses :

- `Modules : …` → `includes.modules`
- `Skills : …` → `includes.skills`
- `Règles : …` → `includes.rules`
- `Fragments de settings : …` → `includes.settings`
- `Compétences : …` → `includes.capabilities`

Les noms sont séparés par des virgules. Une famille absente ou vide
donne une liste vide dans le YAML — ne jamais inventer d'entrée.
L'ordre des noms est conservé tel quel dans le YAML.

### `## Outils masqués`

Les motifs d'actions d'outils masqués dans la session du profil
(`hide_tools`), un par ligne en liste à puces. Les motifs couvrent les
deux nommages quand ils diffèrent (`generate_image` /
`experimental_image_generate` ; `opencode_worktree_*` / `worktree_*`).

### `## Statut`

Une ligne, littérale :

- `Socle (default : true)` — profil toujours disponible, activé par
  défaut à l'ouverture tant que l'utilisateur n'a pas choisi ;
- `Optionnel` — activé sur choix de l'utilisateur.

## Génération

Le skill **`generer-profils`** mène la génération de `profiles.yaml` :
lecture des textes, composition du YAML, **confirmation interactive**
des assets incertains, contrôle de structure et comparaison de la
charge avant/après. Voir son SKILL.md pour la procédure complète.

Rappel : `profiles.yaml` est un artefact généré — toute modification
passe par un profil textuel, puis par une régénération.
