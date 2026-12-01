---
description: "Entretien des guides (mise à jour, élagage)"
default: true
---

# Entretenir les guides

Les guides (skills, règles, fiches, documentation) vieillissent : écrits
quand les outils fonctionnaient d'une certaine façon, ils gardent des
instructions devenues fausses, des doublons et de vieux contournements —
que l'agent applique sans savoir qu'ils sont périmés. Mieux vaut un guide à
jour que deux guides qui se contredisent.

Règles :

- **Un changement d'outil emporte sa mise à jour** — la session qui modifie
  une commande, une convention ou un comportement met à jour, dans le même
  commit, les guides qui le décrivent (skills, règles, fiches,
  documentation). Ne pas laisser derrière soi la description de l'ancien
  fonctionnement.
- **Élaguer en même temps qu'on corrige** — supprimer les contournements
  devenus inutiles, les instructions dupliquées et ce qui est devenu faux,
  plutôt que d'empiler la nouvelle version à côté de l'ancienne.
- **Préférer la mise à jour à l'ajout** — quand un guide traite déjà du
  sujet, le corriger plutôt que d'en créer un nouveau ; garder des
  responsabilités distinctes entre guides, sans deux conseils voisins sur le
  même point.
- **Un guide ajouté en cours de session n'agit qu'aux sessions suivantes** —
  le texte des règles est injecté à l'activation du profil : une session déjà
  ouverte ne reçoit pas les ajouts (seul l'index de l'`AGENTS.md` bouge).
  Ne pas reprocher à une session en cours de ne pas appliquer une règle
  qu'elle n'a pas reçue ; la prochaine session la charge.

Ces règles valent pour deux niveaux de guides : ceux d'opencode-boilersuit
(`skills/`, `rules/`, `modules/*/rules/`, `README.md`, `INSTALL.md`)
et ceux des projets gérés (`agent/knowledge/`, fiches décrites dans
`outils-inhabituels.md`).

Périmètre d'action : une session sur un projet géré entretient les guides du
projet ; les guides d'opencode-boilersuit lui sont hors de portée (copies non
éditables, source non montée) : elle en signale les erreurs et les
obsolescences pour correction dans opencode-boilersuit, sans jamais les
contourner. Sur opencode-boilersuit lui-même, la session entretient l'ensemble.

Ces règles complètent `pourquoi.md` (garder la raison des décisions) et
`outils-inhabituels.md` (documenter ce qu'on ne peut pas deviner).
