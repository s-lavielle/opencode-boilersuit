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
