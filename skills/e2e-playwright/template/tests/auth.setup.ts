/**
 * Connexion : prépare l'état d'authentification réutilisé par les tests.
 *
 * À ADAPTER au formulaire de connexion du projet : les locateurs
 * ci-dessous sont un exemple travaillé (sémantiques, donc résilients).
 *
 * Pourquoi : se connecter une fois (projet `setup`) au lieu de refaire le
 * login dans chaque test — plus rapide, plus stable, et le parcours de
 * connexion n'est vérifié qu'à un seul endroit. Les comptes de test
 * viennent des variables d'environnement : jamais de mot de passe commité.
 */
import { test as setup, expect } from '@playwright/test';

setup('authenticate', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Identifiant').fill(process.env.E2E_USER ?? '');
  await page.getByLabel('Mot de passe').fill(process.env.E2E_PASSWORD ?? '');
  await page.getByRole('button', { name: 'Se connecter' }).click();

  // Preuve de connexion : un élément qui n'existe qu'authentifié.
  await expect(page.getByRole('navigation')).toContainText('Mon compte');

  await page.context().storageState({ path: '.auth/user.json' });
});
