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

Ces règles valent pour les guides du gabarit (`skills/`, `config/rules/`,
`modules/*/rules/`, `README.md`, `INSTALL.md`) comme pour ceux des projets
gérés (`agent/knowledge/`, fiches décrites dans `outils-inhabituels.md`).
Elles complètent `pourquoi.md` (garder la raison des décisions) et
`outils-inhabituels.md` (documenter ce qu'on ne peut pas deviner).
