# Couche entreprise

Ce répertoire porte les dispositifs **transverses à l'entreprise** —
distincts de la source générique du dépôt (`rules/`, `skills/` à la
racine, utiles à n'importe qui) et des spécificités de projet (la
connaissance projet vit dans `agent/knowledge/` du projet concerné).

> Destiné à migrer vers un dépôt qui lui est propre : la mise en page
> est volontairement celle d'un dépôt de source (voir
> `tools/common/sources.py`).

## Ce qui va ici

- `rules/` — consignes permanentes propres à l'entreprise (workflow
  GitLab interne, conventions de nommage, vocabulaire, ...) ;
- `skills/` — procédures propres à l'entreprise.

Mêmes formats que le reste du dépôt : frontmatter YAML pour une règle
(`description`, `default`, `depends`), `SKILL.md` + `skill.yaml` pour
un skill. L'activation par projet est inchangée :

```sh
./opencode-project-py rule enable <projet> <nom>
./opencode-project-py skill enable <projet> <nom>
```

## Ce qui n'y va pas

- les conventions **génériques**, utiles à n'importe qui → `rules/`,
  `skills/` à la racine du dépôt ;
- les savoirs **propres à un projet** → `agent/knowledge/` de ce projet ;
- **jamais de secret** (jeton, mot de passe) — ni ici, ni ailleurs dans
  le versionné.

## Règle des noms

Un nom de dispositif est **unique entre les sources** : un même nom dans
`generique` et `entreprise` est refusé au chargement, avec les deux
fichiers en cause. Pour « remplacer » un dispositif générique, le
désactiver et activer le sien, sous un autre nom : l'état reste lisible
dans le manifeste de l'instance.
