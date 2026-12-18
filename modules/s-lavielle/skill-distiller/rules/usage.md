# Choix de l'outil — module s-lavielle/skill-distiller

Le MCP `s-lavielle/skill-distiller` sert la **synthèse de skills auditable** :
créer un skill maîtrisé à partir de sources (skills existants,
documentations, articles) — sans jamais les copier — et le faire évoluer
quand ses sources bougent. Le workflow 5 étapes (validé par l'utilisateur
à chaque étape) est servi par l'outil lui-même : `skill://skill-distiller/
SKILL.md` (ressources du serveur) — **le lire avant d'agir**.

- **Ouvrir un lot de distillation** (sujet nouveau) → `skill_distiller_init`
- **Contrôler un lot** (traçabilité, étapes complètes, amendements) →
  `skill_distiller_check` — sortie non nulle s'il reste des erreurs
- **Sources bougées** (première étape de réintégration) →
  `skill_distiller_diff` (`fetch: true` pour les sources http(s))
- **Ossature du skill final** (après synthèse amendée) → `skill_distiller_new`
- **Où en est un lot** (reprise de session, session parallèle) →
  `skill_distiller_state` puis `skill_distiller_read`
- **Rendre un résultat** → `skill_distiller_write` avec l'étiquette du
  résultat (`fiche`, `synthese-brute`, `reconciliation`,
  `synthese-reconciliee`, `amendements`, `skill-final`,
  `source:<id>/<fichier>`, `cycle:<date>:<artefact>`) — jamais de chemin :
  c'est skill-distiller qui range

## Mode de travail nominal — « pur MCP »

Rien n'est stocké côté agent : le lot (artefacts + copies figées des
sources) vit chez skill-distiller, dans le projet cible. Une session peut
disparaître en cours de lot : la suivante reprend par `state` puis `read`,
sans autre mémoire. L'agent peut garder des copies de travail chez lui
(fichiers d'échange, répertoire daté du jour), mais rien ne doit en
dépendre.

## Repli

La CLI directe reste possible **dans le sidecar**
(`docker compose exec skill-distiller-mcp skill-distiller <init|check|
diff|new> <sujet>` — même sémantique) : elle lit et écrit les artefacts
en fichiers (`threads/<sujet>/`), visibles dans le projet monté en
`/work`. Le MCP reste la voie nominale : c'est lui qui distribue le
workflow et les garde-fous.
