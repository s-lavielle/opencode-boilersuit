"""Alias de confiance `boilersuit.*` (tier embarqué, non modifiable par le projet).

Famille de confiance de la CLI `boilersuit` — ici le socle **code**, les
alias qui pilotent le lanceur `boilersuit` lui-même :

- lecture (toujours autorisée) : `list`, `module list|info` ;
- jamais exposés : `start`, `restart`, `stop`, `forget`, `sync`, `build`,
  `module enable|disable|generate`, `outillage`, `runtime`, `mcp` — vie de
  l'instance et auto-modification de sa configuration, réservées à
  l'humain.

Ces alias passent par le lanceur `boilersuit` (commande de référence : il
gère lui-même le mode d'exécution host/container). Le paramètre interne
`{project}` est rempli par le serveur avec la racine enregistrée du
projet — l'agent ne le fournit jamais.

Les **commandes relais** — la livraison (`boilersuit.git.push` :
`git push` sur l'hôte, avec l'identité SSH de l'utilisateur,
tools/hostrelay.py), l'ouverture d'URL (`boilersuit.web.open`,
tools/urlrelay.py) et celles que l'utilisateur ajoute — ne sont pas du
code : elles sont déclarées en YAML, socle livré dans
`host-runner/commands/*.yaml`, ajouts du projet dans
`host-commands.d/*.yaml`, canaux de relais dans `host-runner/relays/`
(voir catalog.py et sources.py). Un fichier par commande : à ajouter ou
retirer au besoin, sans toucher au code.
"""

from __future__ import annotations

from pathlib import Path

from catalog import Alias, build_alias

REPO_ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = str(REPO_ROOT / "boilersuit")

# Validateurs (regexps ancrées, appliquées en fullmatch).
# Nom de module : identifiants `auteur/bibliotheque`.
MODULE_PATTERN = r"^[a-z0-9][a-z0-9._/-]*$"

_PROJECT = {"project": {"description": "Racine enregistrée du projet (fournie par le serveur).", "required": True, "pattern": r"^/.*"}}


def _spec(description: str, argv: list[str], params: dict | None = None, **kw) -> dict:
    spec = {"description": description, "argv": argv, "params": params or {}}
    spec.update(kw)
    return spec


BUILTIN_SPECS: dict[str, dict] = {
    # --- tier 1 : lecture, sans effet de bord ---
    "boilersuit.list": _spec(
        "Liste les projets gérés et leur statut.",
        [LAUNCHER, "list"],
    ),
    "boilersuit.module.list": _spec(
        "État des modules du projet (MCP, sidecars, installations image).",
        [LAUNCHER, "module", "list", "{project}"],
        dict(_PROJECT),
    ),
    "boilersuit.module.info": _spec(
        "Détail d'un module.",
        [LAUNCHER, "module", "info", "{name}"],
        {
            "name": {"description": "Nom du module (auteur/bibliotheque).", "required": True, "pattern": MODULE_PATTERN},
        },
    ),
}

BUILTIN: dict[str, Alias] = {
    name: build_alias(
        name,
        spec,
        internal=("project",) if "project" in (spec.get("params") or {}) else (),
        check_binary=True,
    )
    for name, spec in BUILTIN_SPECS.items()
}
