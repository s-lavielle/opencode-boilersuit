# Développer un module

> Public : **contributeurs** — auteurs de modules ajoutés à l'outil.
> Le vocabulaire est partagé : [../concepts.md](../concepts.md) ; le
> mécanisme d'activation : [activation-assets.md](activation-assets.md).
> Première rédaction : 2026-12-18.

## Rôle

Un module packagé un MCP **avec tout ce qu'il lui faut** : sa définition
d'outils, sa partie logicielle quand il en a une, la façon de la monter
dans le conteneur OpenCode, et ses consignes de session. Ce document
décrit l'anatomie du paquet et les points de vigilance de chacun de ses
fichiers — pour qu'une activation suffise ensuite. Les commandes
d'activation restent dans la [référence technique](../../README.md) §
Modules.

## Anatomie

Le nom suit l'amont du MCP embarqué : `modules/<auteur>/<bibliotheque>/`,
et ce chemin est le **nom du module** (`id:` dans `module.yaml` doit le
matcher).

```text
modules/
└── zereight/              un répertoire d'auteur par amont
    └── mcp-gitlab/        un module = <auteur>/<bibliotheque>
        ├── module.yaml      métadonnées (id, description, dépendances, prérequis)
        ├── mcp.jsonc        définition(s) du/des serveur(s) MCP
        ├── compose.yaml     fragment Compose (jetons, montages, seccomp…)
        ├── image/install.sh installation dans l'image Docker (optionnel)
        ├── check.sh         vérifications spécifiques du diagnostic (optionnel)
        ├── rules/           règles chargées avec le module
        └── plugin/          plugins OpenCode chargés avec le module (optionnel)
```

## `module.yaml` — les métadonnées

Champ | Rôle
---|---
`id` | nom du module (`<auteur>/<bibliotheque>`), identifiant partout ailleurs
`description` | résumé affiché par `asset list` / `asset info`
`capabilities` | compétences fournies (`forge`, `mailer`, `browser`…) — deux fournisseurs d'une même compétence sont des alternatives, pas une coexistence
`default` | `true` = socle — activé d'office, `asset disable` le refuse sauf `--force`
`depends` | dépendances vers d'autres assets (`settings`, `skills`, `rules`) — couche basse du graphe, jamais vers le haut
`requires` | prérequis d'environnement vérifiés à l'activation et par le diagnostic : `env` (variables), `host_files` (fichiers hôtes), `binaries`
`image` | script d'installation dans l'image Docker (ex. `image/install.sh`)
`compose` | fragment Compose fusionné à l'exécution
`mcp` | fichier de définition(s) MCP (ex. `mcp.jsonc`)
`rules` | règles chargées avec le module
`plugins` | répertoires de plugins OpenCode chargés avec le module

## Embarquer la partie logicielle du MCP

C'est le cœur du module : amener le logiciel du MCP dans le conteneur, ou
constater qu'il n'y en a pas. Trois stratégies, à choisir selon l'amont :

### 1. Installer dans l'image — `image/install.sh`

Le script est exécuté **en root au build**, uniquement pour les modules
actifs (build arg `MODULES`, voir le `Dockerfile`) : l'image reste
minimale et le cache Docker efficace. Deux règles :

- **épingler et vérifier** : version et empreinte SHA256 du binaire dans
  le script, mise à jour par commit (traçabilité de la chaîne
  d'approvisionnement — voir `modules/github/github-mcp-server/image/install.sh`) ;
- **échouer fort** : `set -e`, un raté d'installation casse le build.

Après un changement d'activation : `./boilersuit build <projet> &&
./boilersuit restart <projet>`.

### 2. Monter depuis l'hôte — fragment Compose

Quand le logiciel vit déjà sur la machine de l'utilisateur (binaire
propriétaire, outil hôte), le fragment Compose du module le monte en
lecture seule :

```yaml
services:
  opencode:
    volumes:
      - ${HOME}/thunderbird-mcp:/opt/thunderbird-mcp:ro
```

Le prérequis correspondant est déclaré dans `requires.host_files` :
l'absence est signalée (`asset check`), pas bloquante.

### 3. Rien à embarquer — MCP distant ou sidecar

Un MCP distant officiel (`penpot/penpot`) ou un sidecar Compose
(`s-lavielle/skill-distiller`) n'a pas de logiciel à monter : le module
porte sa définition (`type: "remote"`, URL, en-têtes) et ses réglages.
Vérifier alors que la topologie est documentée dans les commentaires de
`mcp.jsonc` — c'est souvent le seul endroit où elle se lit.

## Le montage dans le conteneur : `compose.yaml`

Le fragment du module est **fusionné à l'exécution** :

```text
docker compose -f compose.yaml -f modules/<auteur>/<bibliotheque>/compose.yaml …
```

Il porte ce qui manque au cœur : volumes, `env_file` (jetons),
environnement, profil seccomp, service annexe. Deux conventions :

- **jamais de secret dans le catalogue** — les jetons arrivent par un
  fichier hôte monté au conteneur (`env_file`, souvent `required: false`
  pour laisser les commandes de consultation fonctionner sans lui) ;
- **ne pas toucher la stack cœur** — le fragment complète
  `compose.yaml`, il ne le modifie pas.

## `mcp.jsonc` — la définition du MCP

Un objet par serveur, injecté dans le bloc `mcp` du `opencode.jsonc`
(région générée) à l'activation. Deux formes :

- **`type: "local"`** — commande de démarrage et variables
  d'environnement, avec interpolation `{env:VAR}` (ex.
  `modules/zereight/mcp-gitlab/mcp.jsonc`) ;
- **`type: "remote"`** — URL, en-têtes (`Authorization: Bearer
  {env:TOKEN}`), `oauth` (ex. `modules/penpot/penpot/mcp.jsonc`).

Le fichier est **versionné** : documenter la topologie en commentaires,
ne jamais y écrire de valeur propre au projet ni de jeton.

## Règles, plugins, vérifications

- **`rules/`** — consignes de conduite du MCP (usage, contexte de
  session), copiées dans l'instance et chargées **en même temps** que le
  module. Une règle de module ne doit pas y mettre les valeurs propres au
  projet (elles vivent dans les settings) ;
- **`plugin/`** — plugins OpenCode copiés dans l'instance et listés dans
  le tableau `plugins` du `opencode.jsonc` généré ;
- **`check.sh`** — vérifications spécifiques du diagnostic : exécuté
  **dans le conteneur** par `diagnose` (`sh -s`, script fourni par stdin,
  environnement du service disponible). Contrat : silencieux et code 0 si
  tout va bien, message actionnable et code 1 sinon (ex.
  `modules/github/github-mcp-server/check.sh`).

## Checklist : ajouter un module

1. Créer `modules/<auteur>/<bibliotheque>/` (s'inspirer du module le plus
   proche — même variante logicielle) ;
2. Renseigner `module.yaml` (dont `id: <auteur>/<bibliotheque>`) et
   `mcp.jsonc` ; au besoin `compose.yaml`, `image/install.sh`,
   `check.sh`, `rules/`, `plugin/` ;
3. Déclarer les prérequis (`requires`) et les dépendances (`depends`,
   `capabilities`) — c'est ce qui rend l'activation vérifiable ;
4. Activer : `./boilersuit asset enable <projet>
   <auteur>/<bibliotheque>` ; suivre les NOTES de `asset list` (rebuild,
   restart) ;
5. Vérifier : `./boilersuit asset check <projet>` (prérequis,
   `check.sh`) et une session avec le profil qui porte le module.

## Où ça vit dans le code

| Chemin | Rôle |
|---|---|
| `tools/module_config/` | famille « module » du protocole d'assets : métadonnées, copie règles/plugins, régions générées |
| `tools/assets/` | formule d'état, installation, CLI (`asset enable\|disable\|generate`) |
| `tools/deps/` | graphe de dépendances, compétences, sémantique `--cascade` |
| `tools/runner/health.py` | diagnostic : exécution de `check.sh` dans le conteneur |
| `Dockerfile` | build arg `MODULES`, exécution de `image/install.sh` |
| `compose.yaml` (racine) | service `opencode` de base, auquel les fragments se fusionnent |

## Renvois

- [../utilisateur/modules.md](../utilisateur/modules.md) — ce qu'est un
  module du point de vue utilisateur, ce que fait l'activation ;
- [activation-assets.md](activation-assets.md) — le mécanisme de
  filtrage et d'activation ;
- [référence technique](../../README.md) § Modules — commandes,
  catalogue, socle ;
- `agent/knowledge/project/` — décisions et pièges du système
  d'assets.
