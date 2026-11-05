"""Gestion des skills activables d'une instance OpenCode.

Un skill (skills/<nom>/ du dépôt) porte un SKILL.md (frontmatter
name/description) et ses fichiers annexes. Ce tool maintient, pour une
instance donnée :

- le manifeste d'activation : <config-dir>/skills.yaml ;
- la copie des skills actifs : <config-dir>/skills/<nom>/.

État effectif : (socle ∪ enabled) − disabled
- socle : skills marqués `default: true` (skill.yaml) ;
- enabled / disabled : choix explicites du manifeste.

Règles :
- l'absence de manifeste = état inféré des skills déjà installés
  (migration) ; socle pur si le répertoire est vide (instance neuve) ;
- un skill dont `requires.modules` n'est pas satisfait n'est PAS
  installé : signalé « en attente », il s'installe dès que le module
  est actif (réévalué à chaque synchro) ;
- `enable` refuse un skill dont la dépendance module n'est pas satisfaite ;
- les répertoires hors catalogue ne sont jamais modifiés.

Usage :
  skill_config.py list     --skills-dir S --modules-dir M [--config-dir C]
  skill_config.py info     --skills-dir S --modules-dir M <nom>
  skill_config.py enable   --skills-dir S --modules-dir M --config-dir C [--json] <nom>...
  skill_config.py disable  --skills-dir S --modules-dir M --config-dir C [--json] <nom>...
  skill_config.py generate --skills-dir S --modules-dir M --config-dir C [--json]
  skill_config.py active   --skills-dir S --modules-dir M [--config-dir C]
  skill_config.py check    --skills-dir S --modules-dir M --config-dir C
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_context import YamlError, load_yaml_file, parse_yaml  # noqa: E402
from module_config import (  # noqa: E402  (état des modules, rendu des tableaux)
    DESC_MAX,
    effective_active,
    load_modules,
    render_table,
    truncate,
    use_color,
)

MANIFEST = "skills.yaml"
SKILLS_SUBDIR = "skills"

TRUE = ("true", "yes", "1")


# ------------------------------------------------------------- catalogue

def frontmatter_description(path: Path) -> str:
    """Description du skill : champ `description` du frontmatter de SKILL.md."""
    if not path.is_file():
        return ""
    text = path.read_text()
    if not text.startswith("---"):
        return ""
    end = text.find("\n---", 3)
    if end == -1:
        return ""
    try:
        meta = parse_yaml(text[3:end]) or {}
    except YamlError:
        return ""
    return str(meta.get("description") or "")


class Skill:
    def __init__(self, root: Path, name: str):
        self.name = name
        self.dir = root / name
        meta_path = self.dir / "skill.yaml"
        meta = (load_yaml_file(meta_path) or {}) if meta_path.is_file() else {}
        self.id = str(meta.get("id") or name)
        # Le parseur YAML minimal renvoie des chaînes : le booléen est
        # normalisé ici, `default: false` reste donc bien falsy.
        self.is_default = str(meta.get("default") or "").strip().lower() in TRUE
        req = meta.get("requires") or {}
        self.requires_modules = [str(m) for m in (req.get("modules") or [])]
        self.description = frontmatter_description(self.dir / "SKILL.md")

    @property
    def type(self) -> str:
        return "socle" if self.is_default else "optionnel"


def load_skills(root: Path) -> dict[str, Skill]:
    """Skills du catalogue : répertoires portant un SKILL.md."""
    out: dict[str, Skill] = {}
    if not root.is_dir():
        return out
    for d in sorted(p for p in root.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()):
        out[d.name] = Skill(root, d.name)
    return out


# ------------------------------------------------------------ manifeste

def read_manifest(config_dir: Path) -> tuple[list[str], list[str]] | None:
    """(enabled, disabled), ou None si pas de manifeste (migration)."""
    path = config_dir / MANIFEST
    if not path.is_file():
        return None
    data = load_yaml_file(path) or {}
    return ([str(n) for n in (data.get("enabled") or [])],
            [str(n) for n in (data.get("disabled") or [])])


def write_manifest(config_dir: Path, enabled: list[str], disabled: list[str]) -> None:
    lines = [
        "# Skills actifs pour cette instance.",
        "# Géré par `opencode-project skill enable|disable` — ne pas éditer à la main.",
        "enabled:",
    ]
    lines += [f"  - {n}" for n in enabled] if enabled else []
    lines.append("disabled:")
    lines += [f"  - {n}" for n in disabled] if disabled else []
    (config_dir / MANIFEST).write_text("\n".join(lines) + "\n")


def split_state(skills: dict[str, Skill], state: set[str]) -> tuple[list[str], list[str]]:
    """Éclate un état en (enabled, disabled) : optionnels actifs, socle retiré."""
    socle = socle_names(skills)
    return sorted(state - socle), sorted(socle - state)


# ---------------------------------------------------------------- état

def socle_names(skills: dict[str, Skill]) -> set[str]:
    return {n for n, s in skills.items() if s.is_default}


def installed_names(config_dir: Path) -> set[str]:
    base = config_dir / SKILLS_SUBDIR
    if not base.is_dir():
        return set()
    return {p.name for p in base.iterdir() if p.is_dir()}


def infer_state(config_dir: Path, skills: dict[str, Skill]) -> set[str]:
    """État sans manifeste : les skills déjà installés (migration),
    le socle si le répertoire est vide (instance neuve)."""
    installed = installed_names(config_dir) & set(skills)
    return installed or socle_names(skills)


def effective_state(config_dir: Path, skills: dict[str, Skill]) -> set[str]:
    """(socle ∪ enabled) − disabled, ou état inféré sans manifeste."""
    manifest = read_manifest(config_dir)
    if manifest is None:
        return infer_state(config_dir, skills)
    enabled, disabled = manifest
    return (socle_names(skills) | set(enabled)) - set(disabled)


# ------------------------------------------------------- dépendances

def active_module_names(config_dir: Path, modules_dir: Path) -> set[str]:
    modules = load_modules(Path(modules_dir))
    return set(effective_active(Path(config_dir), modules))


def missing_modules(skill: Skill, active_modules: set[str]) -> list[str]:
    return [m for m in skill.requires_modules if m not in active_modules]


# ------------------------------------------------------------- synchro

def sync_skills(config_dir: Path, skills: dict[str, Skill], state: set[str],
                active_modules: set[str]) -> dict:
    """Copie les skills actifs de l'instance, retire les inactifs.

    Un skill bloqué (dépendance module non satisfaite) n'est pas copié,
    mais n'est jamais supprimé s'il est déjà installé : il rejoint
    l'instance dès que le module est actif. Les répertoires hors
    catalogue ne sont jamais touchés."""
    base = config_dir / SKILLS_SUBDIR
    base.mkdir(parents=True, exist_ok=True)

    pending: dict[str, list[str]] = {}
    wanted: set[str] = set()
    for name in sorted(state):
        if name not in skills:
            continue
        missing = missing_modules(skills[name], active_modules)
        if missing:
            pending[name] = missing
        else:
            wanted.add(name)

    for name in sorted(wanted):
        dest = base / name
        if dest.is_dir():
            shutil.rmtree(dest)
        shutil.copytree(skills[name].dir, dest)

    removed = sorted((installed_names(config_dir) & set(skills)) - state)
    for name in removed:
        shutil.rmtree(base / name)

    return {"installed": sorted(wanted), "pending": pending, "removed": removed}


# ----------------------------------------------------------------- CLI

def cmd_list(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    config_dir = Path(args.config_dir) if args.config_dir else None
    state = effective_state(config_dir, skills) if config_dir else None
    explicit = read_manifest(config_dir) is not None if config_dir else False

    state_color = {"actif": "vert", "en attente": "jaune", "inactif": "rouge",
                   "disponible": "jaune"}
    rows = []
    table_rows = []
    for name, sk in skills.items():
        if state is None:
            status = "disponible"
        elif name not in state:
            status = "inactif"
        elif missing_modules(sk, active_modules):
            status = "en attente"
        else:
            status = "actif"
        deps = ", ".join(sk.requires_modules) or "—"
        rows.append({"name": name, "state": status, "type": sk.type,
                     "depends": sk.requires_modules, "description": sk.description})
        table_rows.append([name, (status, state_color[status]), sk.type, deps,
                           truncate(sk.description, DESC_MAX)])
    lines = (
        render_table(["SKILL", "ÉTAT", "TYPE", "DÉPENDANCES", "DESCRIPTION"],
                     table_rows, color=use_color() and not args.json)
        if rows else ["(aucun skill)"]
    )
    lines.append("")
    if state is None:
        lines.append("(pas de projet : ajouter <projet> pour voir l'état d'activation)")
    else:
        actifs = sorted(n for n in state
                        if n in skills and not missing_modules(skills[n], active_modules))
        lines.append(
            "Actifs : " + (", ".join(actifs) if actifs else "(aucun)")
            + ("" if explicit else "  [sans manifeste : socle et skills installés]")
        )
        for name in sorted(n for n in state if n in skills):
            missing = missing_modules(skills[name], active_modules)
            if missing:
                lines.append(f"En attente : {name} (nécessite : {', '.join(missing)})")
        hors = sorted(installed_names(config_dir) - set(skills)) if config_dir else []
        if hors:
            lines.append("Hors catalogue : " + ", ".join(hors) + " (non gérés par la synchro)")
    return {"lines": lines, "rows": rows, "active": sorted(state or []),
            "explicit": explicit}


def cmd_info(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    name = args.names[0]
    if name not in skills:
        raise SystemExit(f"skill inconnu : {name}")
    sk = skills[name]
    lines = [f"Skill : {sk.name}", f"  {sk.description}", f"  type : {sk.type}"]
    if sk.requires_modules:
        lines.append(f"  nécessite les modules : {', '.join(sk.requires_modules)}")
    fichiers = sorted(p.name for p in sk.dir.iterdir())
    lines.append(f"  fichiers : {', '.join(fichiers)}")
    return {"lines": lines}


def cmd_enable(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    config_dir = Path(args.config_dir)
    unknown = [n for n in args.names if n not in skills]
    if unknown:
        raise SystemExit(f"skill(s) inconnu(s) : {', '.join(unknown)}")
    if not args.names:
        raise SystemExit("nom de skill requis")

    refused = {n: missing_modules(skills[n], active_modules) for n in args.names
               if missing_modules(skills[n], active_modules)}
    if refused:
        raise SystemExit("\n".join(
            f"refus : skill {n} : nécessite le module {', '.join(m)}"
            f" — lancez ./opencode-project module enable <projet> {' '.join(m)}"
            " puis recommencez"
            for n, m in refused.items()))

    state = effective_state(config_dir, skills) | set(args.names)
    enabled, disabled = split_state(skills, state)
    write_manifest(config_dir, enabled, disabled)
    result = sync_skills(config_dir, skills, state, active_modules)
    lines = [f"Skills actifs : {', '.join(sorted(state))}"]
    return {"lines": lines, "active": sorted(state), "pending": result["pending"]}


def cmd_disable(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    config_dir = Path(args.config_dir)
    unknown = [n for n in args.names if n not in skills]
    if unknown:
        raise SystemExit(f"skill(s) inconnu(s) : {', '.join(unknown)}")
    if not args.names:
        raise SystemExit("nom de skill requis")

    state = effective_state(config_dir, skills) - set(args.names)
    enabled, disabled = split_state(skills, state)
    write_manifest(config_dir, enabled, disabled)
    result = sync_skills(config_dir, skills, state, active_modules)
    lines = [f"Skills actifs : {', '.join(sorted(state)) if state else '(aucun)'}"]
    return {"lines": lines, "active": sorted(state), "pending": result["pending"]}


def cmd_generate(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    config_dir = Path(args.config_dir)
    state = effective_state(config_dir, skills)
    result = sync_skills(config_dir, skills, state, active_modules)
    connus = sorted(n for n in state if n in skills)
    lines = [f"Skills actifs : {', '.join(connus) if connus else '(aucun)'}"]
    for name in sorted(result["pending"]):
        missing = result["pending"][name]
        lines.append(f"EN ATTENTE {name} : nécessite le module {', '.join(missing)}"
                     f" — ./opencode-project module enable <projet> {' '.join(missing)}")
    return {"lines": lines, "active": connus, "pending": result["pending"]}


def cmd_active(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    """Skills actifs et installables, un par ligne (consommé par les scripts)."""
    config_dir = Path(args.config_dir) if args.config_dir else None
    state = effective_state(config_dir, skills) if config_dir else set(skills)
    names = sorted(n for n in state
                   if n in skills and not missing_modules(skills[n], active_modules))
    return {"lines": names, "active": names}


def cmd_check(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    """État des skills actifs — les dépendances manquantes sont informatives."""
    config_dir = Path(args.config_dir)
    state = effective_state(config_dir, skills)
    lines = []
    pending: dict[str, list[str]] = {}
    for name in sorted(n for n in state if n in skills):
        missing = missing_modules(skills[name], active_modules)
        if missing:
            pending[name] = missing
            lines.append(f"EN ATTENTE {name} : nécessite le module {', '.join(missing)}"
                         f" — ./opencode-project module enable <projet> {' '.join(missing)}")
        else:
            lines.append(f"OK {name}")
    return {"lines": lines, "pending": pending}


COMMANDS = {
    "list": cmd_list,
    "info": cmd_info,
    "enable": cmd_enable,
    "disable": cmd_disable,
    "generate": cmd_generate,
    "active": cmd_active,
    "check": cmd_check,
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=sorted(COMMANDS))
    ap.add_argument("--skills-dir", required=True)
    ap.add_argument("--modules-dir", required=True)
    ap.add_argument("--config-dir")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("names", nargs="*")
    args = ap.parse_intermixed_args(argv)

    if args.action in ("enable", "disable", "generate", "check") and not args.config_dir:
        raise SystemExit(f"{args.action} exige --config-dir")
    if args.action in ("info", "enable", "disable") and not args.names:
        raise SystemExit("nom de skill requis")

    skills = load_skills(Path(args.skills_dir))
    active_modules = (active_module_names(args.config_dir, args.modules_dir)
                      if args.config_dir else set())
    payload = COMMANDS[args.action](args, skills, active_modules)

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for line in payload.get("lines", []):
            print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
