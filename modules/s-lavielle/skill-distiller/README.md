# Module `skill-distiller` — synthèse de skills auditable

Élément **optionnel** — activé/désactivé à la demande. MCP
[`skill-distiller`](https://github.com/s-lavielle/skill-distiller) :
création de skills **maîtrisés** par distillation de sources (skills
existants, documentations, articles) — jamais de copie — et évolution du
skill produit quand ses sources bougent. Chaque règle du skill produit
est tracée à une source ou à un choix explicite de l'utilisateur
(*auditable skill synthesis*).

```text
OpenCode ──HTTP 127.0.0.1:<port>──▶ skill-distiller-mcp (sidecar)
                                     image GHCR amont, projet en /work
```

Sept outils : `skill_distiller_init` / `_check` / `_diff` / `_new`
(commandes de workflow, mêmes sémantiques que la CLI) et
`skill_distiller_state` / `_read` / `_write` (contenu du lot, rendu des
résultats par étiquette). Le workflow (SKILL.md + templates/) est servi
par le serveur lui-même au format Agent Skills
(`skill://skill-distiller/…`) : il est versionné avec l'outil.

## Topologie

La façade MCP tourne dans un **sidecar Compose** qui consomme l'image
GHCR amont (`ghcr.io/s-lavielle/skill-distiller`) : Python et la CLI
vivent chez l'amont, l'image OpenCode reste sans Python ni code
skill-distiller. Le projet cible est monté en `/work` (racine attendue
par la CLI) ; le lot (`threads/<sujet>/`, jamais versionné) y vit.

Le sidecar publie son endpoint sur le **port d'instance**
(`SKILL_DISTILLER_MCP_PORT`, écrit dans `.env.d/<id>.env`) : unique par
instance, en boucle locale uniquement — deux instances avec le module
actif coexistent sans collision.

## Prérequis

Un fichier hôte `~/.config/opencode/s-lavielle.skill-distiller-mcp.env` portant le
jeton Bearer (comme `zereight.gitlab-mcp.env`) :

```
SKILL_DISTILLER_MCP_TOKEN=<jeton aléatoire>
```

Avec la variable, le service refuse toute requête `/mcp` sans
`Authorization: Bearer <jeton>` ; sans elle, il reste ouvert (boucle
locale uniquement). Ne jamais écrire le jeton dans un fichier versionné.

> **Migration (2026-12-18)** : ce fichier s'appelait auparavant
> `skill-distiller-mcp.env` ; un fichier existant se **renomme** plutôt
> que de se recréer.

## Activation

```bash
./boilersuit asset enable <projet> skill-distiller --type module
./boilersuit restart <projet>
```

Pas de build : le sidecar tire son image GHCR au premier démarrage.

## Vérification

`check.sh` (diagnostic `./boilersuit diagnose <projet>`) : sidecar
joignable (`GET /health`), jeton accepté par `/mcp`.

## Désactivation

```bash
./boilersuit asset disable <projet> skill-distiller --type module
./boilersuit restart <projet>
```

## Image et version épinglée

L'image du sidecar est **épinglée par son tag SHA**
(`sha-542a35f` dans `compose.yaml`) — la mettre à jour est une décision
explicite, jamais `latest`. Mise à jour de la version épinglée :
[INSTALL-dev.md](../../INSTALL-dev.md).

## Règles de session

- `rules/usage.md` : choix de l'outil, mode nominal « pur MCP » (le lot
  est la mémoire de l'outil, rien n'est stocké côté agent), repli CLI.
- `rules/session-distillation.md` : jamais de copie, humain à chaque
  étape, traçabilité obligatoire, rendu par étiquette.
