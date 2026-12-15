# Provenance

Copie vendorisée du plugin autonome
[`s-lavielle/opencode-session-info`](https://github.com/s-lavielle/opencode-session-info).

- **Source** : `https://github.com/s-lavielle/opencode-session-info`
- **Commit repris** : `30d6d402cb8ab78e9ed634655a033971f8052e92` (2026-12-15)
  — version 0.1.1 : journal et valeurs suivies, volet latéral
  multi-sections, section `session` dans le vocabulaire par défaut.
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

À terme, cette reprise sera outillée (`boilersuit plugin pull`) : la
copie manuelle décrite ci-dessus ne vaut que pour l'initialisation.
