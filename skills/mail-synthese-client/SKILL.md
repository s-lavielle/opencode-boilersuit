---
name: mail-synthese-client
description: Produit un mail de synthèse des points à valider par le client
---

À l'aide du MCP zereight/mcp-gitlab, recherche toutes les issues ouvertes du projet courant ayant un des labels suivants : "To test", "Evolution".

Pour chaque issue, récupère : iid, titre, labels, milestone, et génère un lien direct vers l'issue (format : https://gitlab.makina-corpus.net/stgs/refonte-stgs/-/work_items/{iid}).

Produis un mail de synthèse en français, orienté client (pas de détails techniques), structuré ainsi :
- Titre : actions projet <mettre ici le nom du projet>
- Section En attente de validation de <mettre ici le nom du client> (issues avec label "To test")
- Section Évolutions (issues avec label "Evolution")
- Ligne de synthèse avec le total des points à valider

Chaque issue doit être présentée sous forme de lien cliquable avec le format :
- [#iid](url) Titre → Statut

Statut = "À tester" pour les issues "To test", "Évolutions" pour "Evolution".

N'inclus PAS les issues sans label de validation, les MR, ni les issues purement techniques.
