# Errata

> Corrections de cas particuliers et défauts connus. Un point qui
> revient devient une proposition de règle, de test ou de check — un
> principe général n'est écrit qu'après ratification.

## Virgule avalée dans le commentaire de fin de région (cosmétique)

**Constaté** : 2026-11-11 (session dispositifs enfichables, test sur
copie de l'instance refonte-stgs).

Quand `rule generate` crée la région `rules` **après** une région
`module-rules` existante, la virgule séparatrice atterrit dans le
commentaire de fin de la région précédente :

```text
    // END module-rules,
    // BEGIN rules — …
```

**Sans effet** : le parseur JSONC de l'outillage et celui d'OpenCode
tolèrent les virgules finales ; les entrées portent leur propre
virgule, le document reste valide (vérifié : chargement OK, 21
entrées). **Correctif possible** : ne jamais poser de séparateur après
une ligne de marqueur (placer la virgule sur une entrée ou laisser le
parseur gérer la virgule finale).

## gortex : crash d'indexation sur dépôts volumineux

**Constaté** : 2026-11-13 (session runtime-container, projet
refonte-stgs) — indépendant du mode d'exécution (les MCP tournent dans
le conteneur OpenCode dans les deux modes).

Le MCP `gortex` s'arrête (`failed: Connection closed: MCP server
process exited`, ou `Request timed out`) sur les dépôts très
volumineux : indexation de ~34 000 fichiers / ~9,9 Go avec un budget
mémoire borné (~3 Go, `GOMEMLIMIT`) alors qu'un « large direct parse »
demande ~24 Go. Les garde-fous du wrapper (`GORTEX_MAX_FILE_SIZE`
50 Mo, exclusions d'archives) ne couvrent pas une **masse** de fichiers
moyens (données, médias, dumps).

**Atténuation** (mécanismes du wrapper, voir
`modules/gortex/image/install.sh`) : exclusions projet
`gortex config exclude add` à la racine du projet (ex. dumps SQL,
uploads) ; seuils ajustables `GORTEX_MAX_FILE_SIZE` et
`GORTEX_MEMLIMIT`. Session dédiée à venir ; si le point revient →
proposition de check ou de garde-fou.
