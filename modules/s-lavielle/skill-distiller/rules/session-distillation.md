# Travail de distillation — module s-lavielle/skill-distiller

Le MCP `s-lavielle/skill-distiller` produit des skills par **distillation de
sources** : on lit une source comme une inspiration, on en extrait la
substance, on arbitre entre les sources, on ajoute ses propres règles, et
on rédige un skill nouveau et autonome. Le sous-titre du produit est son
exigence : *auditable skill synthesis*.

## Règles

- **Jamais de copie.** Un skill étranger n'est jamais repris tel quel
  (boîte noire, langue, conventions inconnues) : ni le texte, ni la
  structure. La valeur est dans la digestion, pas dans la réplication.
- **Humain à chaque étape.** Les cinq étapes (fiche de sources, synthèse
  brute, réconciliation, amendements, skill final) sont validées avec
  l'utilisateur avant de passer à la suivante. Les arbitrages entre
  sources sont des décisions **explicites**, jamais des fusions
  silencieuses.
- **Traçabilité obligatoire.** Chaque point du skill produit est tracé,
  soit à une source (marqueur `[ref]`), soit à un choix explicite de
  l'utilisateur (amendement, avec cible/contenu/conséquence).
  `skill_distiller_check` le vérifie : ne jamais déclarer une étape
  terminée sans un check vert.
- **Les sources sont figées à la distillation** (copie conservée dans le
  lot) : c'est ce qui rend la réintégration possible. Quand une source
  bouge, `skill_distiller_diff` donne l'état ; la réintégration refait le
  processus sur les seuls changements.
- **Résultats rendus par étiquette.** `skill_distiller_write` range au
  bon endroit du lot : donner l'étiquette (`fiche`, `synthese-brute`…),
  jamais inventer un emplacement de fichier.

## Conduite de session

1. Charger le workflow servi par l'outil (`skill://skill-distiller/
   SKILL.md` + `templates/`) plutôt que de le reconstituer de mémoire.
2. `skill_distiller_init` ouvre le lot ; `skill_distiller_state` en donne
   la reprise (toujours l'appeler en début de reprise d'un lot existant).
3. Suivre les étapes dans l'ordre, en rendant chaque résultat par
   `skill_distiller_write`, puis `skill_distiller_check`.
4. Le skill final (`05-`, rendu `skill-final`) est ensuite installé là où
   le projet range ses skills — décision de l'utilisateur, hors du lot.

## Garde-fous de l'outil (à connaître, jamais à contourner)

Sept outils fixes (pas de commande libre), paramètres validés (sujet en
slug, `dir` sur un seul segment), écriture confinée au lot (plafond
512 KiB par contenu), ressources servies depuis une liste fermée. Un code
de sortie CLI non nul est rendu en `isError` — par exemple `check` avec
des erreurs restantes.
