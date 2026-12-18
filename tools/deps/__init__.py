"""Système de dépendances unifié entre assets enfichables.

Un asset est un couple (type, nom) — type parmi `module`, `skill`,
`rule` et `context`. Les dépendances suivent une arborescence de
couches :

    contexte <- module <- skill <- règle

Découpage :
- `graph` : vocabulaire `depends`, graphe, fermetures, cycles, tri ;
- `plan`  : plans `enable` / `disable` avec sémantique `--cascade` ;
- `apply` : application d'un plan sur une instance (sommet de la pile
  d'imports, catalogues importés en différé).
"""
