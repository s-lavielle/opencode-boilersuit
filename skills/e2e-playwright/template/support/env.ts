/**
 * Cible d'exécution des tests : environnement, URL, capacités.
 *
 * Pourquoi : les tests sont rejoués sur plusieurs environnements — local,
 * staging, préprod — depuis l'agent, un poste local ou une CI. La cible
 * se résout ici, en un seul endroit, avec le garde-fou production : aucun
 * test ne doit jamais tourner contre la production, quelle que soit la
 * voie employée (E2E_ENV ou BASE_URL).
 */
import * as fs from 'node:fs';
import * as path from 'node:path';

export interface Capabilities {
  /** L'environnement autorise un reset de la base (local seulement). */
  canResetDatabase: boolean;
}

interface Environments {
  /** Environnements jouables par les tests. */
  playable: string[];
  /** URL de chaque environnement jouable. */
  targets: Record<string, string>;
  /** URLs interdites — au minimum la production (garde-fou). */
  forbidden: string[];
  /** Capacités par environnement (défaut : aucune). */
  capabilities: Record<string, Capabilities>;
}

const environments: Environments = JSON.parse(
  fs.readFileSync(path.join(__dirname, 'environments.json'), 'utf8'));

export interface Target {
  env: string;
  baseURL: string;
  capabilities: Capabilities;
}

function hostname(url: string): string {
  return new URL(url).hostname.toLowerCase();
}

export function resolveTarget(): Target {
  const env = process.env.E2E_ENV ?? 'local';

  if (!environments.playable.includes(env)) {
    throw new Error(
      `Environnement non jouable : ${env} ` +
      `(jouables : ${environments.playable.join(', ')})`);
  }

  const baseURL = process.env.BASE_URL ?? environments.targets[env];
  if (!baseURL) {
    throw new Error(`Aucune URL pour l'environnement ${env} (support/environments.json)`);
  }

  // Garde-fou production : comparaison stricte d'hôte, sur la cible
  // finale (y compris un BASE_URL de secours). `forbidden` liste les
  // noms d'hôte de production, jamais les envs partagés.
  const host = hostname(baseURL);
  for (const forbidden of environments.forbidden) {
    if (hostname(forbidden) === host) {
      throw new Error(
        `Refus : ${baseURL} vise la production (${forbidden}). ` +
        'Les tests e2e ne tournent jamais contre la production.');
    }
  }

  return {
    env,
    baseURL,
    capabilities: environments.capabilities[env] ?? { canResetDatabase: false },
  };
}

export const target: Target = resolveTarget();
