"""Métriques de session : instantanés de consommation pour l'amélioration continue.

OpenCode capture déjà les métriques (tokens, cache, coûts, horodatages)
dans sa base SQLite. Ce module les **relit en lecture seule** et les fige
en instantanés analysables — la base est vivante et nettoyée par OpenCode,
l'export pérennise la donnée sans jamais modifier le fonctionnement des
sessions.

Sous-modules :
- `collect` : lecture de la base, agrégats et indicateurs dérivés ;
- `report` : écriture des instantanés (JSONL) et synthèse console.
"""
