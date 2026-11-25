---
name: e2e-playwright
description: Construit des tests e2e Playwright reproductibles — harnais autonome, specs construites depuis l'exploration du navigateur MCP, rejouables ensuite par un humain ou en CI sans agent. À utiliser quand l'utilisateur veut des tests e2e ou des tests navigateur rejouables, fiabiliser un parcours de façon durable, ou rejouer une recette sur un environnement.
---

# Tests e2e Playwright reproductibles

L'agent **construit** les tests avec le navigateur MCP ; les tests se
**rejouent** ensuite sans agent — poste local ou CI. Rien de ce qui sert
au rejeu ne dépend d'OpenCode.

## En bref

Un harnais `@playwright/test` autonome (souvent un dépôt de tests séparé
du dépôt principal), piloté par `E2E_ENV` / `BASE_URL`, avec un
garde-fou production. Le harnais est matérialisé depuis `template/`, les
specs viennent de l'exploration du parcours dans le navigateur MCP, et
chaque exécution est validée avant d'être livrée.

## Où vivent les tests

Lire `tests.e2e` des settings du projet (fragment `tests-e2e`) :

- `location: separate-repo` (**défaut**) — harnais dans `tests.e2e.dir`
  (défaut `e2e/`), clonage du dépôt dédié (`tests.e2e.repository.gitlab`) ;
  le répertoire est **exclu du dépôt principal** via `.git/info/exclude`
  (local, sans rien committer) ;
- `location: in-repo` — le harnais vit dans le dépôt principal, commité
  avec le code ;
- `tests.e2e.environments` — environnements jouables (défaut : tous ceux
  de `urls`, sauf `production`).

Sans `tests.e2e`, appliquer les défauts ci-dessus.

## Déroulé

1. **Cadrer** : quels environnements, quels parcours, et pour quoi faire
   (non-régression, parcours critique, recette). Une vérification
   ponctuelle ne devient pas un test au hasard.
2. **Matérialiser le harnais** : copier `template/` de ce skill vers la
   destination, adapter `package.json` (nom) et surtout
   `support/environments.json` depuis `urls` / `environments` des settings :
   `playable` = environnements jouables, `forbidden` = `urls.production`
   (garde-fou — ne jamais le retirer), `capabilities` =
   `canResetDatabase: true` pour le local seulement.
3. **Explorer le parcours** dans le navigateur MCP. Si la cible est la
   stack locale de la branche de travail : fenêtre de verrou
   (`ouvrir-fenetre`), et libération en fin de course
   (`liberer-fenetre`). Les **snapshots d'accessibilité** sont la source
   des locateurs.
4. **Écrire les specs** dans `tests/` : un fichier par parcours ;
   locateurs sémantiques (`getByRole`, `getByLabel`, `getByText`) ;
   en tête de chaque test, ce qu'il protège et pourquoi (règle
   `pourquoi.md`) ; les données passent par la fixture
   (`support/fixtures/data.ts`) : identifiants uniques, nettoyage
   idempotent, jamais d'état préexistant.
5. **Rejouer et corriger** : `npm ci` depuis le répertoire du harnais
   (versions exactes du lock), puis `E2E_ENV=<env> npx playwright test`.
   Cible locale de la branche de travail : exécution **sous verrou
   webtest** (règle `worktrees.md`). Boucler jusqu'au vert, puis
   demander la validation des commits.
6. **Livrer** : commits dans le dépôt de tests (règle `commits.md`), fiche
   de rejeu à jour dans son README, savoirs du projet (`maj-knowledge`)
   si le parcours révèle des notions durables.

## Règles de construction

- **Rejouable hors agent** : aucune dépendance à OpenCode, aucune donnée
  « fabriquée à la main » pendant la session. Ce qu'un test a besoin de
  préparer, il le prépare lui-même (fixture de données).
- **Jamais contre la production** : le garde-fou `forbidden` est
  bloquant, pas décoratif. Un besoin « prod » est un signalement à
  l'utilisateur, jamais un contournement.
- **Environnements partagés** (staging, préprod) : pas de reset de base —
  chaque test crée ses données (identifiants uniques) et les nettoie.
  Seul le local peut réinitialiser (`canResetDatabase`).
- **Secrets** : comptes de test et jetons en variables d'environnement
  (`E2E_USER`, `E2E_PASSWORD`, ...), jamais commités.
- **Même chemin d'exécution partout** : agent, humain et CI lancent la
  même commande (`npx playwright test`) — c'est ce qui rend le rejeu
  possible sans agent.

## Ce que le harnais embarque

`template/` : config multi-env (`playwright.config.ts`), résolution de
cible et garde-fou production (`support/env.ts`), fixtures (auth
`storageState`, données seed/cleanup), exemple de spec, `.gitignore`,
README (fiche de rejeu pour un humain). `@playwright/test` y est
épinglé et `package-lock.json` embarqué (versions exactes) : le
regénérer et le committer quand `package.json` change.
