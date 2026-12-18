"""Alias de confiance `boilersuit.*` (tier embarqué, non modifiable par le projet).

Famille de confiance de la CLI `boilersuit`, en quatre tiers :

- lecture (toujours autorisée) : `list`, `validate-settings`,
  `asset list|info`, `worktree list|status` ;
- mutation bornée : les worktrees (`worktree add|remove|close|prune` et
  les actions à jeton `reserve|activate|restore|release|force` — pour ces
  dernières, c'est webtest.py (côté CLI) qui valide le jeton, source
  unique de vérité du verrou de test) et la livraison (`git.push` : push
  d'une branche nommée vers un remote nommé, exécuté sur l'hôte avec
  l'identité SSH de l'utilisateur, tools/hostrelay.py) ;
- effet visible borné : `web.open` — ouvre une URL http(s) dans le
  navigateur par défaut de l'hôte (le lanceur relaie vers le démon
  d'ouverture, tools/urlrelay.py), journaux oblige ;
- jamais exposés : `start`, `restart`, `stop`, `forget`, `sync`, `build`,
  `asset enable|disable|generate`, `profile enable|disable`, `outillage`,
  `runtime`, `mcp` — vie de l'instance et auto-modification de sa
  configuration, réservées à l'humain.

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
NAME_PATTERN = r"^[A-Za-z0-9._-]+$"                    # nom de worktree
# Nom de remote : pas de tiret initial — sinon git reprendrait la valeur
# comme option (`--all`, `--receive-pack=…`) au lieu d'un nom de remote.
REMOTE_PATTERN = r"^[A-Za-z0-9._][A-Za-z0-9._-]*$"
OWNER_PATTERN = r"^[A-Za-z0-9._@-]{1,64}$"             # label de session
TOKEN_PATTERN = r"^[0-9a-f]{32}$"                      # jeton webtest
ASSET_PATTERN = r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$"  # nom d'asset (auteur/bibliotheque pour les modules)

ASSET_TYPES = ("rule", "skill", "module", "settings", "all")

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
    "boilersuit.validate-settings": _spec(
        "Valide les settings du projet (codes de sortie non nuls si incomplet).",
        [LAUNCHER, "validate-settings", "{project}"],
        dict(_PROJECT),
    ),
    # Alias déprécié de `boilersuit.validate-settings` (ancien nom de
    # commande, conservé une version pour les catalogues existants).
    "boilersuit.validate-context": _spec(
        "Déprécié : alias de boilersuit.validate-settings.",
        [LAUNCHER, "validate-settings", "{project}"],
        dict(_PROJECT),
    ),
    "boilersuit.asset.list": _spec(
        "État des assets du projet (règles, skills, modules, fragments).",
        [LAUNCHER, "asset", "list", "{project}"],
        dict(_PROJECT),
    ),
    "boilersuit.asset.info": _spec(
        "Détail d'un asset.",
        [LAUNCHER, "asset", "info", "{name}", "{type}"],
        {
            "name": {"description": "Nom de l'asset.", "required": True, "pattern": ASSET_PATTERN},
            "type": {
                "description": "Famille d'asset (optionnelle).",
                "required": False,
                "enum": list(ASSET_TYPES),
                "flag": "--type",
            },
        },
    ),
    "boilersuit.worktree.list": _spec(
        "Liste les worktrees du projet et l'état du verrou de test.",
        [LAUNCHER, "worktree", "list", "{project}"],
        dict(_PROJECT),
    ),
    "boilersuit.worktree.status": _spec(
        "État du verrou de test et du point d'entrée.",
        [LAUNCHER, "worktree", "status", "{project}"],
        dict(_PROJECT),
    ),

    # --- tier 2 : mutations bornées sur les worktrees ---
    "boilersuit.worktree.add": _spec(
        "Crée <project>/.worktrees/<répertoire> sur <branch> (répertoire = branch par défaut).",
        [LAUNCHER, "worktree", "add", "{project}", "{branch}", "{dir}", "{base}"],
        {
            **_PROJECT,
            "branch": {"description": "Branche du worktree.", "required": True, "pattern": REF_PATTERN},
            "dir": {"description": "Répertoire du worktree (défaut : branche, '/' → '-').", "required": False, "pattern": NAME_PATTERN},
            "base": {"description": "Point de départ de la branche (optionnel).", "required": False, "pattern": REF_PATTERN, "flag": "--base"},
        },
    ),
    "boilersuit.worktree.remove": _spec(
        "Supprime un worktree (refusé si un test est en cours).",
        [LAUNCHER, "worktree", "remove", "{project}", "{name}"],
        {
            **_PROJECT,
            "name": {"description": "Nom du worktree.", "required": True, "pattern": NAME_PATTERN},
        },
    ),
    "boilersuit.worktree.close": _spec(
        "Supprime un worktree de lot livré (branche poussée, arbre strictement propre).",
        [LAUNCHER, "worktree", "close", "{project}", "{name}"],
        {
            **_PROJECT,
            "name": {"description": "Nom du worktree.", "required": True, "pattern": NAME_PATTERN},
        },
    ),
    "boilersuit.worktree.prune": _spec(
        "Balaye les worktrees de lots livrés.",
        [LAUNCHER, "worktree", "prune", "{project}"],
        dict(_PROJECT),
    ),
    "boilersuit.worktree.reserve": _spec(
        "Prend le verrou de test, retourne un jeton.",
        [LAUNCHER, "worktree", "reserve", "{project}", "{owner}"],
        {
            **_PROJECT,
            "owner": {"description": "Label de la session détentrice.", "required": True, "pattern": OWNER_PATTERN, "flag": "--owner"},
        },
    ),
    "boilersuit.worktree.activate": _spec(
        "Le webroot servi pointe sur le worktree <name> (tests web).",
        [LAUNCHER, "worktree", "activate", "{project}", "{name}", "{token}"],
        {
            **_PROJECT,
            "name": {"description": "Nom du worktree.", "required": True, "pattern": NAME_PATTERN},
            "token": {"description": "Jeton du verrou de test.", "required": True, "pattern": TOKEN_PATTERN, "flag": "--token"},
        },
    ),
    "boilersuit.worktree.restore": _spec(
        "Remet le webroot à l'état initial.",
        [LAUNCHER, "worktree", "restore", "{project}", "{token}"],
        {
            **_PROJECT,
            "token": {"description": "Jeton du verrou de test.", "required": True, "pattern": TOKEN_PATTERN, "flag": "--token"},
        },
    ),
    "boilersuit.worktree.release": _spec(
        "Libère le verrou de test (après restore).",
        [LAUNCHER, "worktree", "release", "{project}", "{token}"],
        {
            **_PROJECT,
            "token": {"description": "Jeton du verrou de test.", "required": True, "pattern": TOKEN_PATTERN, "flag": "--token"},
        },
    ),
    "boilersuit.worktree.force": _spec(
        "Reprend la main sur un verrou PÉRIMÉ uniquement.",
        [LAUNCHER, "worktree", "force", "{project}", "{owner}"],
        {
            **_PROJECT,
            "owner": {"description": "Label de la session détentrice.", "required": True, "pattern": OWNER_PATTERN, "flag": "--owner"},
        },
    ),
    # Livraison : pousse sur l'hôte, avec l'identité SSH de l'utilisateur
    # (relais hôte en mode container, voir tools/hostrelay.py). `branche`
    # (et non `branch`) garde la signature de l'alias git-push des
    # catalogues projets : même appel, seul le nom d'alias change.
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
