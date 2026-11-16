# Contexte projet — validation

> Première rédaction : 2026-11-12 (IDEA-010). Concerne
> `tools/project_context/` et `config/project-context.schema.json`.

## En bref

Le `project-context.yaml` de chaque instance est validé par un vrai
**JSON Schema** (Draft 2020-12), lu depuis `config/project-context.schema.json`
et contrôlé par la bibliothèque `jsonschema`. Deux validations
complémentaires : la **présence** (extensions `x-required` /
`x-recommended`, listes de chemins points) et la **conformité** (types,
formats, structure). Une valeur vide est une valeur absente : elle
relève de la présence, jamais de la typisation. La bibliothèque est
portée par l'hôte (`pip install --user 'jsonschema[format]'`, mode
classique) ou par l'image d'outillage (mode container) — voir
`architecture-outillage.md`.

## En détail

### Répartition des contrôles

| Contrôle | Source | Absence / violation → |
|---|---|---|
| présence obligatoire | `x-required` (chemins points) | `incomplete`, code 1 |
| présence recommandée | `x-recommended` | avertissement, code 0 |
| types, formats, structure | JSON Schema (`jsonschema`) | `invalid`, code 3 |
| YAML ou schéma illisible | parseur / chargement | `invalid`, code 3 |

Les violations de schéma dominent : un contexte à la fois incomplet et
en violation sort `invalid` (3). Le fichier d'état garde les deux
listes (`missing_*`) et y ajoute les violations (`errors=`).

### Choix de conception (pourquoi)

- **JSON Schema plutôt qu'une liste de chemins** : types, formats
  (uri, email), structure des sous-éléments (`people`,
  `conventions.main_branches`, `tickets.labels`), propriétés inconnues
  refusées
  (`additionalProperties: false`, strictesse validée — elle attrape les
  fautes de frappe) — plus l'aide à la saisie dans les IDE
  (`yaml-language-server`).
- **`urls` ouvert aux noms d'environnements libres** : un projet peut
  avoir un environnement hors triptyque local/staging/production (ex.
  `pre-production`) et doit pouvoir donner son URL ; `environments`
  accepte déjà les noms libres. Les clés de `urls` sont donc validées
  par un motif (minuscules, chiffres, tirets) et non par une liste
  fermée ; les trois clés canoniques restent exigées en présence
  (`x-required`). Le motif les exclut explicitement (lookahead) : elles
  sont décrites dans `properties` (aide à la saisie des IDE) et, le
  motif les couvrant aussi sinon, une valeur fautive produirait deux
  violations identiques pour un même chemin.
- **Extensions `x-required` / `x-recommended`** : JSON Schema ne connaît
  que `required` (clés directes d'un objet), alors que la sémantique
  historique obligatoire/recommandée s'exprime en chemins points
  (`repository.gitlab.url`) et alimente le fichier d'état lu par les
  agents. `required` standard est donc réservé aux structures
  imbriquées (clé obligatoire dans un élément de `people`) ; une clé
  imbriquée manquante rend le contexte `invalid`, pas `incomplete`.
- **Schéma en `.json`, pas en YAML** : le parseur YAML minimal
  (`project_context/yaml.py`) refuse les collections flow, formes
  naturelles en JSON Schema (`type: [string, "null"]`) ; le JSON est lu
  par la bibliothèque standard.
- **Valeur vide = absente** (convention du squelette) : toute violation
  portant sur une valeur absente (null, chaîne vide, collection vide)
  est ignorée par la conformité. `""` sur un champ `format: uri` ne
  produit donc pas d'erreur de format, seulement un chemin obligatoire
  manquant — le squelette neuf reste `incomplete`, jamais `invalid`.

### Pièges à connaître

- **`format: uri` silencieux sans l'extra `format`.** La bibliothèque
  `jsonschema` seule ne vérifie pas uri : le `FormatChecker` a besoin de
  l'extra `[format]` (`pip install 'jsonschema[format]'`, voir
  INSTALL.md). Sans lui, la validation URI laisse passer n'importe quoi
  **sans signaler quoi que ce soit** (constaté sur jsonschema 4.26).
  Le format `email` est vérifié nativement. Le test
  `test_format_violation_is_invalid` échoue si l'extra est absent : il
  tient lieu de check.
- **`resolve_path` descend dans les listes** (`people.0.email`) : les
  chemins d'erreur jsonschema s'y rapportent. Les chemins
  `x-required`/`x-recommended`, eux, restent limités aux mappings.
- **Import tardif de `jsonschema`** : l'import est local à
  `check_schema`, pour que le parseur YAML et les contrôles de présence
  restent sans dépendance. Bibliothèque absente → `YamlError` explicite
  (code 3) portant la commande d'installation.

### Faire évoluer le contexte

Ajouter une catégorie (services, documentation, domains, …) = éditer
`config/project-context.schema.json` (structure, puis les listes `x-*`
si elle entre dans la présence obligatoire ou recommandée), sans
modification de code. La synchronisation recopie le schéma dans chaque
instance et retire l'ancien `project-context.schema.yaml` (remplacé en
2026-11).
