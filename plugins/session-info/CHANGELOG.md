# Changelog

## 0.2.0 — 2026-12-14

- **Vocabulaire déporté** : le plugin ne porte plus aucune section, ni
  aucun libellé, ni la nature des données — il reste un mécanisme. Le
  vocabulaire vient des options du plugin (`sections` ordonnées, qui
  ferment le vocabulaire, + `labels`) et le volet le reçoit dans le
  modèle `info`. Sans `sections`, le vocabulaire est ouvert (toute
  section acceptée, affichée par sa clé).
- **Migration** : les défauts de 0.1.x (sections et libellés en dur)
  disparaissent — une mise à jour exige de déclarer son vocabulaire dans
  la configuration du plugin.
- **Volet** : titres de section plus visibles (13 px, gras) et sections
  repliables au clic — dès deux lignes ; une ligne unique reste ouverte,
  le repli se mémorise pendant la session.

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
