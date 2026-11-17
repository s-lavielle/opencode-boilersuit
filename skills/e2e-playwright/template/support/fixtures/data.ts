/**
 * Fixture de données : prépare les cas à tester, puis nettoie.
 *
 * Pourquoi : les tests tournent sur des environnements partagés (staging,
 * préprod) où personne ne réinitialise la base. Chaque test crée donc ses
 * propres données — avec des identifiants uniques, pour ne jamais
 * interférer avec une exécution parallèle — et les retire ensuite, de
 * façon idempotente (un rejeu partiel ne laisse rien derrière).
 *
 * Usage :
 *
 *   test('créer un devis', async ({ page, request, data }) => {
 *     const nom = data.unique('devis');
 *     const rep = await request.post('/api/devis', { data: { nom } });
 *     if (!rep.ok()) throw new Error(`seed impossible : ${rep.status()}`);
 *     data.onCleanup(() => request.delete(`/api/devis/${nom}`));
 *
 *     await page.goto('/devis');
 *     await expect(page.getByText(nom)).toBeVisible();
 *   });
 *
 * Le nettoyage s'exécute après chaque test — réussi ou non — en ordre
 * inverse d'enregistrement ; un nettoyage qui échoue fait échouer le
 * test (des données laissées derrière sont un signal, pas un détail).
 */
import {
  test as base,
  expect,
  APIRequestContext,
  TestInfo,
} from '@playwright/test';

type Cleanup = (request: APIRequestContext) => Promise<void>;

export class DataFixture {
  private seq = 0;
  private cleanups: Cleanup[] = [];

  /** Identifiant de l'exécution, commun à tous les tests du run. */
  readonly runId: string;

  constructor(testInfo: TestInfo) {
    this.runId = `${Date.now().toString(36)}-w${testInfo.workerIndex}`;
  }

  /** Identifiant unique et lisible, à mêler aux données créées. */
  unique(label: string): string {
    this.seq += 1;
    return `${label}-${this.runId}-${this.seq}`;
  }

  /** Enregistre un nettoyage, exécuté en fin de test (ordre inverse). */
  onCleanup(cleanup: Cleanup): void {
    this.cleanups.push(cleanup);
  }

  /** Nettoyage idempotent : chaque étape reste tentée même si l'une échoue. */
  async cleanup(request: APIRequestContext): Promise<void> {
    const errors: string[] = [];
    for (const cleanup of this.cleanups.reverse()) {
      try {
        await cleanup(request);
      } catch (error) {
        errors.push(String(error));
      }
    }
    this.cleanups = [];
    if (errors.length) {
      throw new Error(`Nettoyage incomplet :\n${errors.join('\n')}`);
    }
  }
}

export const test = base.extend<{ data: DataFixture }>({
  data: async ({ request }, use, testInfo) => {
    const data = new DataFixture(testInfo);
    await use(data);
    await data.cleanup(request);
  },
});

export { expect };
