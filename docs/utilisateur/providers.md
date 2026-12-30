# Les fournisseurs de modèles

## Aucune API d'inférence par défaut

La **configuration de base** de l'outil — `config/opencode.jsonc`, à la
racine du dépôt de l'outil — n'embarque **aucune API d'inférence** : à
l'installation, la configuration est celle normale d'OpenCode, les
comptes se relient par `/connect` ou `opencode auth login`. Un
fournisseur s'ajoute à la demande.

## Ajouter, lister, retirer

```bash
./boilersuit provider add mimo --preset mimo
```

Un **preset** donne l'adresse du service et la variable de clé
attendues ; la saisie libre (`--base-url`, `--model`, `--api-key-env`,
…) couvre tout autre fournisseur. `provider remove` retire le
fournisseur et nettoie les modèles par défaut qui le référencent. La
syntaxe complète, les presets et les exemples :
[commandes.md](../commandes.md) § Providers d'inférence.

## Les clés : une variable d'environnement, jamais un secret dans le dépôt

`--api-key-env <VAR>` (ou la variable du preset) nomme la variable
d'environnement portant la clé : les clés sont toujours référencées
comme `{env:VAR}`, **jamais écrites en clair** dans la configuration de
base, qui est versionnée dans le dépôt.

Vos clés vivent dans votre fichier de variables,
`~/.config/opencode/boilersuit.env` :

- les variables à déclarer :
  [variables-environnement.md](variables-environnement.md) ;
- obtenir une clé : [INSTALL.md](../../INSTALL.md) § 1.3 ;
- sans clé : relier le compte par `/connect`, comme dans OpenCode nu.

## Ce que devient la configuration des instances

`provider add` inscrit le fournisseur dans `config/opencode.jsonc` — la
configuration de base, commune à tous vos projets — puis résout aussitôt
la configuration de **toutes les instances enregistrées** : elles en
héritent. L'effet pour OpenCode demande le redémarrage de chacune :

```bash
./boilersuit restart <projet>
```

Pour un fournisseur limité à **une seule instance** : le déclarer dans
sa surcharge
(`opencode-home/<instance>/.config/opencode/opencode.surcharge.jsonc`,
voir [surcharges.md](surcharges.md)).

## Le modèle par défaut

`provider add` accepte `--default-model <fournisseur/modèle>` et
`--title-model <fournisseur/modèle>` ; `--no-default-model` laisse
OpenCode choisir. `provider list` affiche les modèles posés.

## Pour aller plus loin

- Les variables à déclarer :
  [variables-environnement.md](variables-environnement.md).
- Limiter les modèles IA d'un projet : [projets.md](projets.md).
- La référence des commandes : [commandes.md](../commandes.md).
- Côté OpenCode : [fournisseurs](https://opencode.ai/docs/providers/),
  [modèles](https://opencode.ai/docs/models/).
