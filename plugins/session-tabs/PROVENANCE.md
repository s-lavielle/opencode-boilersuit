# Provenance

Copie vendorisée du plugin autonome
[`s-lavielle/opencode-session-tabs`](https://github.com/s-lavielle/opencode-session-tabs).

- **Source** : `https://github.com/s-lavielle/opencode-session-tabs`
- **Commit repris** : `dc4a6473b1c08cb16901b8f6607103e9aff9d318` (2026-12-11)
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
