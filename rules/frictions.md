---
description: "Frictions de session : capturer, faire remonter, distiller"
default: true
---

# Frictions de session : capturer, faire remonter, distiller

Chaque session produit des frottements qui ne figurent jamais dans le diff :
une abstraction confuse contournée, une hypothèse fausse corrigée en route,
un test qui affirme la mauvaise chose, une correction de l'utilisateur. Ce
signal disparaît à la fermeture de la fenêtre, et la session suivante
redécouvre le même piège. Le but : le récupérer avant qu'il ne s'évapore,
puis en tirer des règles durables quand il revient.

Règles :

- **Capturer** — consigner les frottements au fil de l'eau (ou au plus tard
  au point de contrôle de fin de session) dans la sauvegarde de contexte
  (`sauve-context`, section « Frictions & corrections ») : une étiquette
  (`doc-gap`, `human-correction`, `brittle-test`, `missing-test`,
  `inconsistent-impl`, `stale-todo`, `principle-violation`, `duplication`),
  l'incident, et la leçon candidate quand elle est claire (vide sinon). Ce
  qui se note : ce qui a gêné le travail sur le projet, y compris les
  problèmes préexistants rencontrés — ni le bruit de fond, ni la conduite de
  la session.
- **Point de contrôle** — la capture est une question posée par le harness
  (fin de session, `sauve-context`), pas une simple consigne au fil de
  l'eau : l'auto-déclaration spontanée n'est pas fiable. Si du code a été
  modifié sans rien noter, se poser explicitement la question avant de clore.
- **Distiller** — règle de promotion : le même problème deux fois, ou 2 à 3
  déblocages humains sur le même thème, deviennent une proposition de règle,
  de test ou de check — plus jamais une simple note (traitement par
  `maj-knowledge`).
- **Errata et ratification** — les corrections de cas particuliers vont dans
  un errata ; un principe général n'est promu qu'après ratification par une
  personne. Le GC propose, l'humain ratifie.

Ces règles valent pour les projets gérés (frictions dans `agent/context/`,
savoirs dans `agent/knowledge/`) et pour opencode-boilersuit lui-même. Une
friction sur un guide d'opencode-boilersuit hors de portée se signale (voir
`entretien-guides.md`). Voir aussi `pourquoi.md` (garder la raison des
décisions) et `pilotage-session.md` (formaliser ce qui manquait après une
tentative ratée).
