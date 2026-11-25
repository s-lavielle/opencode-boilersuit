# Tests e2e

Tests Playwright reproductibles : ils se rejouent ici, **sans agent** —
sur un poste local ou en CI — contre l'environnement de votre choix
(local, staging, préprod ; jamais la production).

## En bref

```bash
npm ci                      # première fois (versions exactes du lock)
E2E_ENV=staging npm test    # rejouer la suite sur staging
npm run report              # rapport HTML du dernier run
```

## En détail

### Prérequis

Node 20+ et npm. Les navigateurs Playwright :

```bash
npx playwright install --with-deps chromium
```

### Rejouer sur un environnement

La cible se choisit avec `E2E_ENV` (nom d'environnement déclaré dans
`support/environments.json`). `BASE_URL` permet de viser une URL ad hoc
(revue, bac à sable) ; le garde-fou production s'applique quand même.

| Commande | Cible |
|---|---|
| `npm test` / `E2E_ENV=local npm test` | stack locale |
| `E2E_ENV=staging npm test` | recette |
| `E2E_ENV=preprod npm test` | préproduction |
| `BASE_URL=http://localhost:3000 npm test` | URL ad hoc |

### Garde-fou production

Les tests ne tournent **jamais** contre la production : toute exécution
dont la cible a l'hôte listé dans `forbidden` (la production, dans
`support/environments.json`) s'arrête avant le premier test. C'est
volontairement bloquant : un test e2e crée et supprime des données.

### Les environnements (`support/environments.json`)

- `playable` : environnements ouverts aux tests ;
- `targets` : URL de chacun (à remplir depuis les settings du projet) ;
- `forbidden` : URLs interdites — au minimum la production ;
- `capabilities` : `canResetDatabase`, vrai pour le local seulement.
  Sur les environnements partagés, les tests créent leurs propres
  données et les nettoient (voir ci-dessous).

### Ajouter un test

Un fichier par parcours dans `tests/`, avec en tête de fichier ce que le
test protège. Locateurs sémantiques (`getByRole`, `getByLabel`) plutôt
que sélecteurs CSS : ils suivent l'interface, pas le balisage.

Les données passent par la fixture `data` (`support/fixtures/data.ts`) :
`unique()` pour des identifiants propres à l'exécution, `onCleanup()`
pour le nettoyage — jamais d'état préexistant :

```ts
import { test, expect } from '../support/fixtures/data';

test('créer un devis', async ({ page, request, data }) => {
  const nom = data.unique('devis');
  const rep = await request.post('/api/devis', { data: { nom } });
  if (!rep.ok()) throw new Error(`seed impossible : ${rep.status()}`);
  data.onCleanup(() => request.delete(`/api/devis/${nom}`));

  await page.goto('/devis');
  await expect(page.getByText(nom)).toBeVisible();
});
```

L'authentification est préparée une fois par `tests/auth.setup.ts` (à
adapter au formulaire du projet) et stockée dans `.auth/` (jamais
commité). Les comptes de test viennent des variables d'environnement :

```bash
E2E_USER=... E2E_PASSWORD=... E2E_ENV=staging npm test
```

### CI

Pas encore de job de CI — volontaire : la commande de rejeu est la même
partout. Quand il en faudra un, il n'aura qu'à lancer `npm ci`,
`npx playwright install --with-deps chromium` puis `npx playwright test`
avec l'`E2E_ENV` choisi, et publier le rapport HTML en artefact.
