"""Système de dépendances unifié entre dispositifs enfichables.

Un dispositif est un couple (type, nom) — type parmi `module`, `skill`
et `rule`. Les dépendances suivent une arborescence de couches :

    module <- skill <- règle

Découpage :
- `graph` : vocabulaire `depends`, graphe, fermetures, cycles, tri ;
- `plan`  : plans `enable` / `disable` avec sémantique `--cascade` ;
- `apply` : application d'un plan sur une instance (sommet de la pile
  d'imports, catalogues importés en différé).
"""
