# Registre des repositories de skills connus

> Première rédaction : 2026-11-24.

## En bref

`skill-repositories.yaml`, à la racine du dépôt, liste les dépôts qui
hébergent des collections de skills : source de **découverte** aujourd'hui,
future source d'**import** pour nourrir les skills du projet. Aucune
fonctionnalité ne le consomme encore — c'est un registre de référence.
Détail du format : `docs/developpeur/skill-repositories.md`.

## En détail

### Rôle (décision, 2026-11-24)

Le registre garde la trace des sources de skills repérées (collections,
bibliothèques, systèmes, index), avec leur état de vérification. Il est
volontairement minimal : il attend un usage futur (découverte, ingestion)
avant de gagner des fonctionnalités.

### Entrées

Chaque entrée porte : `id` (unique, forme `<owner>-<nom-en-kebab>`),
`name`, `owner`, `url`, `type` (`skills_collection`, `skills_library`,
`skill_system_orchestrator`, `personas_and_skill_bundles`,
`index_catalogue`), `scope` (domaines couverts), `description` et
`verification`. Un `index_catalogue` est une source de découverte, à ne
pas importer en bloc.

### États de vérification

- `verified_current_search` — vérifié lors de la recherche courante ;
- `verified_in_prior_search` — vérifié lors d'une recherche antérieure ;
- `url_needs_validation` — URL non confirmée : **exclu de toute ingestion
  automatisée** jusqu'à validation.

### État (2026-11-24)

9 entrées inscrites. Une entrée de la liste d'origine reste hors du
registre : ses coordonnées (`id`, `name`, `owner`, `url`) n'étaient pas
fournies — à compléter quand elles seront connues. L'URL de l'entrée
`mugluck-ux-ui-agent-skills` a été normalisée (espace parasite) et reste
`url_needs_validation`.
