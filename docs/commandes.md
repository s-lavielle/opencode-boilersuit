# Commandes

## Appel

```text
./boilersuit <commande> <projet>
```

`<projet>` est un chemin de répertoire ou un alias enregistré
(`alias`). Le détail par famille suit.

| Commande | Rôle |
|---|---|
| `start` / `stop` / `restart` | cycle de vie du conteneur OpenCode et des runners |
| `build` | reconstruit l'image Docker du conteneur OpenCode |
| `status` / `list` / `diagnose` | état d'une instance / de toutes les instances / diagnostic complet |
| `pair` | génère un lien d'appairage pour OpenCode Desktop |
| `client status\|install` | client graphique (OpenCode Desktop) : état, installation |
| `opencode <projet> …` | relaie une commande de la CLI OpenCode dans le conteneur |
| `hostcheck` | valide les commandes hôtes du projet (alias `boilersuit.*` et commandes déclarées) |
| `config resolve\|explain` | résout / explique la configuration d'une instance (artefact dérivé) |
| `forget` | supprime une instance (jamais le projet source) |
| `module` | gestion des modules : `list`, `info`, `enable`, `disable`, `generate`, `check`, `active`, `servers`, `refresh-rules` |
| `capability` | dictionnaire des compétences fournies par les modules |
| `provider list\|add\|remove` | API d'inférence de la configuration de base (aucune par défaut) |
| `outillage build` | construit l'image d'outillage (CLI et runners) |
| `alias list\|add\|remove` | alias de projets (noms courts pour les chemins) |

## Configuration des instances

```bash
./boilersuit config resolve <projet>    # force la résolution (diagnostic)
./boilersuit config explain <projet>    # provenance de chaque clé (base / modules / surcharge)
```

La personnalisation d'une instance vit dans la surcharge, jamais dans
l'artefact `opencode.jsonc` (réécrit à chaque résolution) :
[utilisateur/surcharges.md](utilisateur/surcharges.md).

## Providers d'inférence

```bash
./boilersuit provider add mimo --preset mimo          # presets : mimo, ovhcloud,
./boilersuit provider add acme --base-url https://…   # openai-compatible, ou saisie libre
./boilersuit provider list
./boilersuit provider remove mimo
```

`--api-key-env <VAR>` (ou la variable du preset) nomme la variable
d'environnement portant la clé : jamais de secret dans la
configuration de base, qui est versionnée. L'usage : [utilisateur/providers.md](utilisateur/providers.md) ;
les variables à déclarer :
[utilisateur/variables-environnement.md](utilisateur/variables-environnement.md).

## Modules

```bash
./boilersuit module list <projet>                         # état des modules
./boilersuit module enable <projet> zereight/mcp-gitlab   # --cascade : + dépendances
./boilersuit build <projet> && ./boilersuit restart <projet>   # si image/compose
./boilersuit module disable <projet> zereight/mcp-gitlab
```

- `enable` dit ce que l'activation implique (rebuild image, restart,
  prérequis à fournir) ; `--cascade` tire aussi les dépendances ; après
  un changement de modules, `build` puis `restart` appliquent.

Ce qu'est un module et son usage :
[utilisateur/modules.md](utilisateur/modules.md).

## Alias de projets

```bash
./boilersuit alias list
./boilersuit alias add mon-projet ~/projets/mon-projet
./boilersuit alias remove mon-projet
```

Un alias inconnu ne devine pas : l'erreur liste les alias enregistrés.

## Client graphique

```bash
./boilersuit client status [<projet>]   # plateforme, référence, serveur
./boilersuit client install             # télécharge et installe sur l'hôte
```

`client install` exécute la chaîne dpkg/apt **sur l'hôte** via le
relais de commandes (`boilersuit.client.install`) : retrait de l'ancien
client, installation du build téléchargé. La fenêtre de mot de passe
(pkexec) reste le consentement de l'humain ; `--manuel` affiche la
procédure sans rien exécuter. Le détail :
[utilisateur/installation-client.md](utilisateur/installation-client.md).

## Image d'outillage

La CLI `boilersuit` et les deux runners tournent **toujours** dans
l'image d'outillage (bootstrap en `docker build` direct tant qu'elle
est absente) ; son rebuild : `./boilersuit outillage build`. Rien à
installer sur l'hôte, pas même Python.
