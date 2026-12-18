# Modules autonomes : gortex, penpot et skill-distiller

> Première rédaction : 2026-11-24 (audit d'INSTALL.md). Concerne
> `modules/zzet/gortex/`, `modules/penpot/penpot/` et `modules/s-lavielle/skill-distiller/`.
> Complète `image-docker.md` (localisation des composants) et
> `errata.md` (défauts connus). Mise à jour : 2026-11-27 — skill-distiller
> et le patron sidecar.

Trois modules autonomes — ni forge (voir `modules-forge.md`), ni mail
(voir `modules-mail.md`), ni outillage de session (`host-runner.md`,
`worktrees.md`) :

| Module | Rôle | Pièces |
|---|---|---|
| `gortex` | Graphe de connaissance du code du dépôt (exploration, relations, blast radius) — MCP local | `image/install.sh` (binaire épinglé), `mcp.jsonc`, règles d'usage |
| `penpot` | Maquettes Penpot, lecture et écriture — MCP **distant** officiel de l'instance (`design.penpot.app`) | `compose.yaml` + `check.sh`, `mcp.jsonc`, règles usage/session |
| `skill-distiller` | Distillation de sources en skills traçables — façade MCP en **sidecar** (image GHCR amont) | `compose.yaml` (service + port d'instance), `mcp.jsonc` (remote), `check.sh`, règles usage/session |

- **gortex** : binaire installé au build (pattern d'épinglage
  `modules-forge.md`, `GORTEX_VERSION` dans `image/install.sh`) ; aucun
  secret, aucun montage Compose. La méthode d'usage (impact en
  `summary_only` d'abord, IDs de symboles qualifiés) vit dans
  `modules/zzet/gortex/rules/usage.md` ; défaut connu sur dépôts volumineux :
  `errata.md` (crash d'indexation, exclusions possibles).
- **penpot** : rien n'est installé dans l'image (module sans
  `image/`) ; la clé MCP personnelle vit dans
  `~/.config/opencode/penpot.penpot-mcp.env` (`PENPOT_MCP_KEY`, fragment Compose
  `required: false`), et `check.sh` la teste par poignée MCP contre
  `design.penpot.app`.
- **skill-distiller** (2026-11-27) : rien n'est installé dans l'image —
  la façade MCP (Python) tourne dans un **sidecar** qui consomme l'image
  GHCR amont épinglée (`ghcr.io/s-lavielle/skill-distiller`, tag SHA
  dans `compose.yaml`) : notre image reste sans Python ni code amont.
  Deux particularités : (1) le sidecar publie son endpoint sur le
  **port d'instance** `SKILL_DISTILLER_MCP_PORT` (clé dérivée de
  `.env.d/<id>.env`, voir `architecture-execution.md`), en boucle
  locale — le `mcp.jsonc` (type remote) l'interpolate par `{env:…}` ;
  (2) le jeton Bearer (`SKILL_DISTILLER_MCP_TOKEN`) vit dans
  `~/.config/opencode/s-lavielle.skill-distiller-mcp.env` et sert aux deux bouts
  (en-tête `Authorization` côté client, contrôle côté serveur). Piège
  Compose : `environment:` **écrase** `env_file:` pour une même clé — le
  jeton ne circule que par `env_file`. `check.sh` sonde `/health` et
  vérifie que le jeton est accepté par `/mcp`.

Activation : `boilersuit asset enable <projet> <module> --type module`,
puis `build` + `restart` pour gortex (binaire dans l'image), `restart`
seul pour penpot et skill-distiller (rien à builder ; le sidecar tire
son image au premier démarrage). Procédures détaillées :
`modules/zzet/gortex/README.md`, `modules/penpot/penpot/README.md` et
`modules/s-lavielle/skill-distiller/README.md` —
ne pas dupliquer ici.
