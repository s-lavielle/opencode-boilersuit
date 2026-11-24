# Modules autonomes : gortex et penpot

> Première rédaction : 2026-11-24 (audit d'INSTALL.md). Concerne
> `modules/gortex/` et `modules/penpot/`. Complète `image-docker.md`
> (localisation des composants) et `errata.md` (défauts connus).

Deux modules autonomes — ni forge (voir `modules-forge.md`), ni mail
(voir `modules-mail.md`), ni outillage de session (`host-runner.md`,
`worktrees.md`) :

| Module | Rôle | Pièces |
|---|---|---|
| `gortex` | Graphe de connaissance du code du dépôt (exploration, relations, blast radius) — MCP local | `image/install.sh` (binaire épinglé), `mcp.jsonc`, règles d'usage |
| `penpot` | Maquettes Penpot, lecture et écriture — MCP **distant** officiel de l'instance (`design.penpot.app`) | `compose.yaml` + `check.sh`, `mcp.jsonc`, règles usage/session |

- **gortex** : binaire installé au build (pattern d'épinglage
  `modules-forge.md`, `GORTEX_VERSION` dans `image/install.sh`) ; aucun
  secret, aucun montage Compose. La méthode d'usage (impact en
  `summary_only` d'abord, IDs de symboles qualifiés) vit dans
  `modules/gortex/rules/usage.md` ; défaut connu sur dépôts volumineux :
  `errata.md` (crash d'indexation, exclusions possibles).
- **penpot** : rien n'est installé dans l'image (module sans
  `image/`) ; la clé MCP personnelle vit dans
  `~/.config/opencode/penpot-mcp.env` (`PENPOT_MCP_KEY`, fragment Compose
  `required: false`), et `check.sh` la teste par poignée MCP contre
  `design.penpot.app`.

Activation : `boilersuit asset enable <projet> <module> --type module`,
puis `build` + `restart` pour gortex (binaire dans l'image), `restart`
seul pour penpot. Procédures détaillées : `modules/gortex/README.md` et
`modules/penpot/README.md` —
ne pas dupliquer ici.
