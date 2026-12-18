# Tests e2e reproductibles (harnais Playwright)

> Première rédaction : 2026-11-17. Concerne le skill `e2e-playwright`,
> le fragment de contexte `tests-e2e` et la règle
> `modules/microsoft/playwright-mcp/rules/usage.md`.

## En bref

Les tests e2e d'un projet géré vivent dans un **harnais
`@playwright/test` autonome** — souvent un dépôt de tests séparé du
dépôt principal — que l'agent **construit** depuis le navigateur MCP et
qui se **rejoue** sans agent : poste local ou CI, même commande
(`E2E_ENV=<env> npx playwright test`). Le settings du projet dit où il vit
et sur quels environnements il tourne (`tests.e2e`, fragment
`tests-e2e`) ; la production est un garde-fou bloquant, jamais une
cible.

## En détail

### Pourquoi

- **Reproductibilité** : version de `@playwright/test` épinglée +
  `package-lock.json`, même chemin d'exécution partout (agent : conteneur
  OpenCode via le module microsoft/playwright-mcp ; humain ; CI), zéro dépendance à
  OpenCode au moment du rejeu.
- **Hors dépôt principal par défaut** (« pas forcément dans le dépôt ») :
  `tests.e2e.location` vaut `separate-repo` (défaut) ou `in-repo`. Le
  clone du dépôt de tests vit sous la racine du projet (seul chemin monté
  du conteneur OpenCode), exclu du dépôt principal via
  `.git/info/exclude` — le dépôt de tests est versionné à part.
- **Multi-environnements** : la cible vient des `urls` du contexte
  (local, staging, préprod…), sélectionnée par `E2E_ENV`, `BASE_URL`
  restant un override ad hoc. La production figure dans `forbidden` et
  toute exécution visant son hôte s'arrête **avant le premier test**
  (comparaison stricte d'hôte, y compris via `BASE_URL`).
- **Environnements partagés** : pas de reset de base hors local
  (`canResetDatabase`). Les tests créent leurs données — identifiants
  uniques par exécution — et les nettoient (nettoyage idempotent,
  fixture `data`). L'authentification est préparée une fois
  (`storageState`), comptes de test en variables d'environnement.

### Où sont les pièces

- skill `e2e-playwright` : procédure agent + `template/` de harnais ;
- fragment `settings/tests-e2e/` : section `tests.e2e`, **optionnelle**
  (aucune présence exigée — le harnais applique ses défauts sans section) ;
- règle `modules/microsoft/playwright-mcp/rules/usage.md` : « vérification à rejouer »
  renvoie au harnais.

### Points d'ancrage agent

- **Construction** : parcours exploré dans le navigateur MCP, snapshots
  d'accessibilité comme source des locateurs sémantiques, docstring
  « ce que le test protège » en tête de chaque test (règle `pourquoi.md`) ;
- **Rejeu local de la branche de travail** : sous verrou webtest
  (règle `worktrees.md`) ;
- **Avant livraison** : `npx playwright test` vert sur la cible visée,
  commits validés (règle `commits.md`), fiche de rejeu du harnais à jour.
