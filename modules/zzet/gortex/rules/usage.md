# Choix de l'outil — module zzet/gortex

Le MCP `zzet/gortex` indexe le dépôt en graphe : une requête remplace plusieurs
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

## Méthode d'impact (hybride)

1. `change.impact` **en `summary_only` d'abord** : les compteurs par
   profondeur suffisent ; le détail complet est très coûteux en tokens.
2. Résoudre l'**ID de symbole qualifié** via `search.symbols` avant tout
   appel `relations`/`change` : un nom brut peut renvoyer vide sans erreur.
3. Le graphe ne couvre que le code statique : compléter par `search.text`
   sur les **identifiants d'injection** (ex. ids de services) et quelques
   greps ciblés sur les couches non-code (wiring/config, tests, docs).
4. Ne jamais conclure « aucun test » sur la seule foi du graphe : vérifier
   les tests par endpoints/scénarios.

Si une réponse du graphe porte un avertissement de complétude, vérifier par
une lecture ciblée avant d'agir. Ne pas interroger le graphe pour une
lecture simple : la requête coûte plus cher qu'une lecture.

Mesure des économies : `gortex savings` (shell) ; `response.stats` donne la
taille des réponses de la session. Le catalogue MCP n'est qu'une fraction de
gortex : la CLI (`gortex --help`) complète — `savings`, `doctor`, `files`,
`trace`, `wakeup`, `affected`… à préférer via le shell quand c'est plus
direct qu'un outil MCP.
