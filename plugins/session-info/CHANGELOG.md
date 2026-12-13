# Changelog

## 0.1.1 — 2026-12-13

- Section `session` ajoutée au vocabulaire par défaut : métainformation de
  la session (profil, mode, ticket…), section où d'autres plugins publient
  leur contexte.

## 0.1.0 — 2026-12-13

Première version.

- **Journal** (`panel_publish`) : entrées datées, append-only, plafonnées,
  corrigibles (`panel_unpublish`).
- **Valeurs suivies** (`panel_set` / `panel_unset`) : emplacements à clé
  remplacés à l'identique, clés à points pour les sous-niveaux.
- **Volet latéral** « Informations de session » : arbre des valeurs suivies
  au-dessus du journal, par section.
- **Lecture** (`panel_info`) : le modèle complet, pour mettre à jour sans
  dupliquer.
- Sections configurables par les options du plugin (`options.sections`).
