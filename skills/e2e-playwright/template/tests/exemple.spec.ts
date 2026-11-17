/**
 * Test de fumée : la cible répond et une page se charge.
 *
 * Ce qu'il protège : vérifie que le harnais est correctement branché sur
 * l'environnement visé (E2E_ENV / BASE_URL) — un échec ici dit « ce n'est
 * pas le test, c'est la cible ». À garder même quand les vrais parcours
 * arriveront.
 *
 * Les fixtures (auth, données) s'importent depuis support/fixtures/ :
 * voir README.md, « Ajouter un test ».
 */
import { test, expect } from '../support/fixtures/data';

test('la page d’accueil répond et affiche un titre', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveTitle(/.+/);
});
