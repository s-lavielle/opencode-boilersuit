# Les modules

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Première rédaction : 2026-12-27.

## Ce que cette page couvre

Ce qu'est un module, ce qu'il apporte à un projet, et comment l'activer
ou le retirer. Le cas particulier de chaque module (jeton, vérification,
dépannage) vit dans son propre README ; les commandes en détail restent
dans [README.md](../../README.md) § Modules.

## Un module : un MCP et tout ce qu'il lui faut

Un **module** apporte une fonctionnalité au projet — le plus souvent un
**MCP**, un serveur d'outils pour l'agent — avec tout ce qu'il lui faut
pour tourner :

- la **définition du MCP** : ses outils, son démarrage, ses réglages ;
- sa **partie logicielle**, quand il en a une : installée dans l'image
  Docker, montée depuis votre machine, ou déjà ailleurs (service
  distant) ;
- son **montage** dans le conteneur OpenCode : volumes, variables,
  services annexes ;
- ce qui va avec : les **consignes de session** données à l'agent, et un
  **diagnostic**.

Le tout dans un seul répertoire du catalogue :
`modules/<auteur>/<bibliotheque>/`. Le nom du module **est** son chemin
(`zereight/mcp-gitlab`) : il dit d'où vient le MCP embarqué.

Un module **non activé n'existe pas** pour le projet : ni outil, ni
processus, ni consigne.

## Les modules de socle

Deux modules sont actifs d'office sur chaque projet — le fonctionnement
de base de l'outil — et leur désactivation est refusée sauf `--force` :

- **`boilersuit/project-runner`** — l'outil `run` : exécute une commande
  dans le conteneur applicatif du projet ;
- **`boilersuit/host-runner`** — les outils `host_list` / `host_run` :
  exécute des alias de commandes hôtes pré-déclarés.

Le détail : [README.md](../../README.md) § Les runners.

## Activer ou retirer un module

```bash
./boilersuit module list <projet>       # état des modules du projet
./boilersuit module enable <projet> zereight/mcp-gitlab   # --cascade : + dépendances
./boilersuit build <projet> && ./boilersuit restart <projet>   # si l'activation l'annonce
./boilersuit module disable <projet> zereight/mcp-gitlab  # --cascade : + dépendants
```

L'activation est **mémorisée** : elle tient aux redémarrages et aux
régénérations de configuration. `module enable` annonce ce qu'elle
implique — l'appliquer ensuite :

- **`rebuild image`** — le module installe son logiciel dans l'image :
  `build` puis `restart` ;
- **`restart`** — un fragment Compose ou une nouvelle image : `restart`
  suffit ;
- **prérequis** — variables ou fichiers qu'il vous demande (voir plus
  bas).

`module disable` retire le module et régénère la configuration de
l'instance.

## Ce que le module attend de vous

Un module déclare ses **prérequis** — variables d'environnement, fichiers
hôtes, binaires. Ils sont vérifiés à l'activation et au diagnostic, et
signalés sans bloquer. Les **jetons** vivent tous dans un seul fichier,
sur votre machine : [variables-environnement.md](variables-environnement.md)
— jamais dans le dépôt.

## Une compétence, plusieurs fournisseurs

Chaque module couvre une **compétence** (`forge`, `mailer`,
`browser`…) : deux modules de même compétence sont des **alternatives**,
pas une accumulation — le projet en garde un fournisseur actif. La vue
d'ensemble :

```bash
./boilersuit capability list <projet>
```

Activer un second fournisseur propose une **substitution motivée**.

## Où regarder

| Besoin | Où |
|---|---|
| État et détail d'un module | `module list`, `module info <nom>` |
| Diagnostic (prérequis, en attente) | `module check`, `boilersuit diagnose <projet>` |
| Le cas particulier d'un module | `modules/<auteur>/<bibliotheque>/README.md` |
| Les commandes en détail | [README.md](../../README.md) § Modules |
| Les jetons et clés | [variables-environnement.md](variables-environnement.md) |
