---
description: "Style et lisibilité des contenus documentaires"
default: true
---

# Documentation : style et lisibilité

Les contenus documentaires produits du projet (issues, commentaires, documentation MD,
etc.) sont destinés à être lus **par des humains et par des agents IA**.
Conserver ce double public à l'esprit : ce qui est facile à lire
pour une IA peut être pénible pour un humain.

Principes :

- Adopter un style **concis et lisible par des humains**.
- **Contrôler la longueur** des informations produites : éviter le verbeux,
  mais détailler quand c'est nécessaire.
- Introduire le propos, présenter les enjeux et concepts clés **avant**
  d'entrer dans le détail.
- Quand un contenu un peu long doit être produit, structurer en deux
  sections : **« En bref »** d'abord (résumé très concis, en quelques
  lignes, des tenants et aboutissants), puis **« En détail »**.

Où appliquer :

| Contenu | Application |
|---|---|
| Contenu d'issue GitLab ou commentaire GitLab | oui |
| Contextes enregistrés par l'agent (`agent/context/`) | non — destinés principalement aux agents |
| Documentation structurée (ensemble de documents MD) | à évaluer — l'important est que tout reste lisible par un humain ; structurer le propos (intro, enjeux, concepts clés, puis détail) est souvent la bonne approche |
