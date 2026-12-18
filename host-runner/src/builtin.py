"""Alias de confiance `boilersuit.*` (tier embarqué, non modifiable par le projet).

Famille de confiance de la CLI `boilersuit`, en trois tiers :

- lecture (toujours autorisée) : `list`, `asset list|info` ;
- mutation bornée : la livraison (`git.push` : push d'une branche nommée
  vers un remote nommé, exécuté sur l'hôte avec l'identité SSH de
  l'utilisateur, tools/hostrelay.py) ;
- effet visible borné : `web.open` — ouvre une URL http(s) dans le
  navigateur par défaut de l'hôte (le lanceur relaie vers le démon
  d'ouverture, tools/urlrelay.py), journaux oblige ;
- jamais exposés : `start`, `restart`, `stop`, `forget`, `sync`, `build`,
  `asset enable|disable|generate`, `outillage`, `runtime`, `mcp` — vie de
  l'instance et auto-modification de sa configuration, réservées à
  l'humain.

Tous ces alias passent par le lanceur `boilersuit` (commande de
référence : il gère lui-même le mode d'exécution host/container). Le
paramètre interne `{project}` est rempli par le serveur avec la racine
enregistrée du projet — l'agent ne le fournit jamais.
"""

from __future__ import annotations

from pathlib import Path

from catalog import Alias, build_alias

REPO_ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = str(REPO_ROOT / "boilersuit")

# Validateurs (regexps ancrées, appliquées en fullmatch).
REF_PATTERN = r"^[A-Za-z0-9._][A-Za-z0-9._/-]*$"       # branche ou réf git
# Nom de remote : pas de tiret initial — sinon git reprendrait la valeur
# comme option (`--all`, `--receive-pack=…`) au lieu d'un nom de remote.
REMOTE_PATTERN = r"^[A-Za-z0-9._][A-Za-z0-9._-]*$"
# Nom de module : identifiants `auteur/bibliotheque`.
ASSET_PATTERN = r"^[a-z0-9][a-z0-9._/-]*$"

ASSET_TYPES = ("module", "all")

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
    "boilersuit.asset.list": _spec(
        "État des modules du projet (MCP, sidecars, installations image).",
        [LAUNCHER, "asset", "list", "{project}"],
        dict(_PROJECT),
    ),
    "boilersuit.asset.info": _spec(
        "Détail d'un module.",
        [LAUNCHER, "asset", "info", "{name}", "{type}"],
        {
            "name": {"description": "Nom du module (auteur/bibliotheque).", "required": True, "pattern": ASSET_PATTERN},
            "type": {
                "description": "Famille d'asset (optionnelle).",
                "required": False,
                "enum": list(ASSET_TYPES),
                "flag": "--type",
            },
        },
    ),

    # --- tier 2 : mutation bornée — la livraison ---
    # Pousse sur l'hôte, avec l'identité SSH de l'utilisateur (relais
    # hôte en mode container, voir tools/hostrelay.py). `branche` (et non
    # `branch`) garde la signature de l'alias git-push des catalogues
    # projets : même appel, seul le nom d'alias change.
    "boilersuit.git.push": _spec(
        "Publie <branche> vers <remote> sur le dépôt distant du projet.",
        [LAUNCHER, "git-push", "{project}", "{branche}", "{remote}"],
        {
            **_PROJECT,
            "branche": {"description": "Branche à publier.", "required": True, "pattern": REF_PATTERN},
            "remote": {"description": "Nom du remote (défaut : origin).", "required": False, "pattern": REMOTE_PATTERN, "default": "origin"},
        },
        timeout=300,
    ),

    # --- tier 3 : effet visible borné (ouverture d'une page) ---
    "boilersuit.web.open": _spec(
        "Ouvre une URL http(s) dans le navigateur par défaut de l'hôte.",
        [LAUNCHER, "open-url", "{url}"],
        {
            "url": {"description": "URL http(s) à ouvrir.", "required": True, "pattern": r"^https?://\S+$"},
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
