# Provenance

Copie vendorisée du plugin autonome
[`s-lavielle/opencode-session-tabs`](https://github.com/s-lavielle/opencode-session-tabs).

- **Source** : `https://github.com/s-lavielle/opencode-session-tabs`
- **Commit repris** : `2bca23c34a5efc69dfd85bbd2d5afebdacaa163a` (2026-12-11)
  — consolidation : ouverture confirmée par observation, refus des
  sessions inconnues, file bornée (TTL 24 h, plafond 50).
- **Licence** : MIT

## Politique de synchro

Les corrections se font **d'abord dans le dépôt autonome** (où le code a
son suivi et ses limites connues au README), puis la copie est reprise
ici délibérément : remplacer le contenu de ce répertoire par la version
visée, et mettre à jour le commit ci-dessus. Seul ce fichier reste
propre à boilersuit lors de la resynchronisation.

Le bundle `gui-experimental.cjs` est pré-construit et commité dans le
dépôt source (voir `gui-src/` pour la chaîne de build) ; la copie
l'emporte tel quel, `plugin_config.install` l'installant dans l'instance
avec le reste du plugin.
