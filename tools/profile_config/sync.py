"""Installation du plugin `profiles` et génération de ses données.

Le plugin installé (`<config-dir>/plugins/profiles/`) ne dépend ni du
checkout ni de la CLI : ce module précalcule dans son `data.json` tout
ce qui dépend des catalogues —

- les profils (description, `default`, `includes`, disponibilité pour
  le projet) ;
- leur fermeture de dépendances (`tools/deps/`), inconnus et « en
  attente » ;
- la table des serveurs MCP par module (espace de noms -> module),
  base du masquage des modules absents d'un profil ;
- les règles `bundle: true`, déjà livrées par `instructions` du
  opencode.jsonc : le plugin ne doit pas les ré-injecter en session ;
- les guides MCP condensés (convention `guide-mcp.md` à la racine d'un
  module) : ils remplacent le texte de présentation du serveur,
  long et générique — le détail vit dans un skill chargé à la demande.

Ordre : `plugin_config.install` (copie propre) **puis** `sync_data` —
la copie efface le répertoire cible, y compris un `data.json` antérieur.
Le contenu des dispositifs n'est pas copié ici : le plugin lit les
copies d'instance déjà maintenues (`rules/`, `skills/`,
`modules/<auteur>/<bibliotheque>/rules/`).
"""

from __future__ import annotations

import json
from pathlib import Path

import plugin_config
from deps.graph import fmt

from .catalog import Profile
from .state import effective_state

DATA_NAME = "data.json"
PLUGIN_NAME = "profiles"


def servers_map(snap) -> dict[str, str]:
    """Espaces de noms MCP -> module qui les déclare (base du masquage)."""
    out: dict[str, str] = {}
    for name, mod in snap.modules.items():
        for ns in getattr(mod, "servers", {}) or {}:
            out[str(ns)] = name
    return out


def bundle_rules(snap) -> list[str]:
    """Règles `bundle: true` déjà livrées par `instructions` du opencode.jsonc.

    Le plugin les saute à l'injection (entrées de profil) : un même
    texte ne doit jamais entrer deux fois en contexte.
    """
    out: list[str] = []
    for name, rule in snap.rules.items():
        if not getattr(rule, "bundle", False):
            continue
        if snap.config_dir and name not in snap.wanted.get("rule", set()):
            continue  # non activée dans le projet : pas livrée non plus
        out.append(name)
    return sorted(out)


GUIDE_NAME = "guide-mcp.md"


def guidance_map(snap) -> dict[str, str]:
    """Définitions MCP remplacées par espace de noms (convention `guide-mcp.md`).

    Un module qui porte un `guide-mcp.md` à sa racine fait remplacer le
    texte de présentation de ses serveurs par le contenu de ce fichier ;
    un fichier réduit à du frontmatter (contenu vide) **supprime** la
    présentation. Pourquoi : une définition MCP ne doit jamais embarquer
    de règle de session — les règles vivent dans `rules/` du module et ne
    sont chargées qu'avec le profil.
    """
    from rule_config.catalog import strip_frontmatter

    out: dict[str, str] = {}
    for name, mod in snap.modules.items():
        mod_dir = getattr(mod, "dir", None)
        path = mod_dir / GUIDE_NAME if mod_dir is not None else None
        if path is None or not path.is_file():
            continue
        # Vide après frontmatter = suppression voulue : l'entrée reste.
        text = strip_frontmatter(path.read_text()).strip()
        for ns in (getattr(mod, "servers", {}) or {}):
            out[str(ns)] = text
    return out


def _write_payload(dest_root: Path, snap) -> list[str]:
    """Copie les textes des assets dans la charge du plugin (`data/`).

    Le contenu voyage avec le profil : le plugin ne dépend ni des copies
    d'instance ni de l'état d'activation pour LIRE un texte — seule
    exception, le chargement paresseux des skills consulte la copie
    d'instance (`<config-dir>/skills/`) pour décider d'injecter le corps
    ou non. Le veto reste respecté : un asset désactivé dans le projet
    (`disabled`) n'est pas livré (« non activé n'existe pas »).
    """
    import shutil

    from rule_config.catalog import strip_frontmatter

    data = dest_root / "data"
    if data.is_dir():
        shutil.rmtree(data)
    data.mkdir(parents=True, exist_ok=True)

    def wanted(kind: str, name: str) -> bool:
        return not snap.config_dir or name in snap.wanted.get(kind, set())

    written: list[str] = []
    for name, rule in snap.rules.items():
        src = getattr(rule, "file", None)
        if src is None or not src.is_file() or not wanted("rule", name):
            continue
        dest = data / "rules" / f"{name}.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(strip_frontmatter(src.read_text()), encoding="utf-8")
        written.append(f"rule {name}")
    for name, mod in snap.modules.items():
        if not wanted("module", name):
            continue
        mod_dir = getattr(mod, "dir", None)
        for rel in getattr(mod, "rules", []) or []:
            src = mod_dir / rel if mod_dir is not None else None
            if src is None or not src.is_file():
                continue
            dest = data / "modules" / name / src.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(strip_frontmatter(src.read_text()), encoding="utf-8")
            written.append(f"module {name}")
    for name, sk in snap.skills.items():
        sk_dir = getattr(sk, "dir", None)
        src = sk_dir / "SKILL.md" if sk_dir is not None else None
        if src is None or not src.is_file() or not wanted("skill", name):
            continue
        dest = data / "skills" / name / "SKILL.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        written.append(f"skill {name}")
    return written


def profile_payload(profiles: dict[str, Profile], snap) -> dict:
    """Données du catalogue pour le plugin, fermetures incluses."""
    from .cli import profile_status

    available = effective_state(snap.config_dir, profiles) if snap.config_dir else set(profiles)
    out: dict = {
        "profiles": {},
        "servers": servers_map(snap),
        "bundle": bundle_rules(snap),
        "guidance": guidance_map(snap),
    }
    for name, prof in profiles.items():
        status = profile_status(snap, prof)
        out["profiles"][name] = {
            "description": prof.description,
            "default": prof.is_default,
            "available": name in available,
            "includes": prof.includes,
            "hide_tools": prof.hide_tools,
            "capabilities": status.get("capabilities", {}),
            "notes": status.get("notes", []),
            "closure": [{"kind": k, "name": n} for (k, n) in sorted(status["closure"])],
            "unknown": [fmt(n) for n in status["unknown"]],
            "pending": {fmt(n): causes for n, causes in status["pending"].items()},
        }
    return out


def orphan_rules(profiles: dict[str, Profile], snap) -> list[str]:
    """Règles ni `bundle: true` ni portées par un profil : leur texte ne
    serait livré nulle part. Signalées à la génération."""
    covered: set[str] = set()
    for prof in profiles.values():
        covered |= {n for (k, n) in prof.nodes() if k == "rule"}
    return sorted(
        name for name, rule in snap.rules.items()
        if not rule.bundle and name not in covered
    )


def sync_data(config_dir: Path, profiles: dict[str, Profile], snap) -> Path:
    """Écrit charge (`data/`) et `data.json` (si le plugin est installé)."""
    dest = Path(config_dir) / plugin_config.SUBDIR / PLUGIN_NAME / DATA_NAME
    if not dest.parent.is_dir():
        return dest
    _write_payload(dest.parent, snap)
    dest.write_text(
        json.dumps(profile_payload(profiles, snap), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return dest


def install(config_dir: Path, profiles: dict[str, Profile], snap) -> Path:
    """Installe les plugins cœur puis génère les données du plugin profiles."""
    plugin_config.install(Path(config_dir))
    return sync_data(Path(config_dir), profiles, snap)
