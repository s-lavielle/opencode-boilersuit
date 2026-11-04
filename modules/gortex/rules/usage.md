# Choix de l'outil — module gortex

Le MCP `gortex` indexe le dépôt en graphe : une requête remplace plusieurs
lectures de fichiers.

- **Explorer / localiser du code** (où est X, que fait ce module, par où
  commencer une tâche) → `explore`, `search`, `read` (extrait ciblé)
- **Relations** (qui appelle quoi, implémentations, usages) et **blast
  radius** (« si je change ça, qu'est-ce qui casse ? ») → `relations`,
  `trace`, `change` (impact)
- **Édition** : demander le contexte et l'impact avant de modifier →
  `edit` / `change` avec aperçu avant application
- **Lire en entier un fichier déjà identifié** → outil built-in `read`
- **Recherche de texte littérale ponctuelle** → `grep`

Ne pas interroger le graphe pour une lecture simple : la requête coûte
plus cher qu'une lecture. Si une réponse du graphe porte un avertissement
de complétude, vérifier par une lecture ciblée avant d'agir.
