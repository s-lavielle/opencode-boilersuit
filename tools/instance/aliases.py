"""Alias de projets — noms courts pour les chemins (`opencode-home/aliases.yaml`).

Un alias évite de taper le chemin complet d'un projet dans les commandes
`boilersuit <cmd> <projet>` et `boilersuit worktree <repo>` : `stgs` au lieu
de `/home/…/selectour`. Le registre est un état local du checkout (comme
`.env.d/` et `opencode-home/.ports`), hors versionné.

Résolution : **un vrai répertoire gagne toujours sur un alias** — un chemin
existant n'est jamais remplacé par une substitution surprise. Le registre est
réécrit intégralement par `alias add` / `alias remove` (un commentaire ajouté
à la main n'y survit pas).

Le format est volontairement minimal — un mapping `nom: "chemin"`, une entrée
par ligne, `#` pour les commentaires — lu par le parseur YAML sous-ensemble
de `project_settings.yaml`, écrit avec les mêmes conventions de guillemets.
"""

from __future__ import annotations

import re
from pathlib import Path

from common.errors import CommandError
from common.paths import ALIASES_FILE
from project_settings.yaml import YamlError, load_yaml_file

# Noms simples : pas de `/` (ressemblerait à un chemin), pas de `-` initial
# (ressemblerait à une option).
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

HEADER = "# Alias de projets — nom: chemin (géré par `boilersuit alias`).\n"


def load_aliases(registry: Path | None = None) -> dict[str, str]:
    """Registre alias → chemin. Registre absent : {} ; illisible : CommandError."""
    path = Path(registry) if registry else ALIASES_FILE
    if not path.is_file():
        return {}
    try:
        data = load_yaml_file(path) or {}
    except YamlError as exc:
        raise CommandError(f"Registre d'alias illisible ({path}) : {exc}")

    aliases: dict[str, str] = {}
    for name, value in data.items():
        if (not isinstance(name, str) or not NAME_RE.match(name)
                or not isinstance(value, str) or not value.strip()):
            raise CommandError(
                f"Registre d'alias invalide ({path}) : entrée « {name} » — "
                f"attendu un nom simple (lettres, chiffres, . _ -) et un chemin.")
        aliases[name] = value
    return aliases


def _quote(value: str) -> str:
    """Scalaire doublement quoté, échappements minimaux (fiable par le parseur)."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def save_aliases(aliases: dict[str, str], registry: Path | None = None) -> Path:
    """Réécrit intégralement le registre (trié, entête standard)."""
    path = Path(registry) if registry else ALIASES_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [HEADER]
    lines += [f"{name}: {_quote(target)}\n"
              for name, target in sorted(aliases.items())]
    path.write_text("".join(lines), encoding="utf-8")
    return path


def resolve_project(arg: str | Path, registry: Path | None = None) -> Path:
    """Résout un argument `<projet>`/`<repo>` : chemin réel d'abord, alias ensuite.

    Un vrai répertoire (relatif au répertoire courant ou absolu) gagne
    toujours sur un alias du même nom. Sinon l'alias est cherché, et sa cible
    doit exister. Rien ne correspond : erreur listant les alias connus.
    """
    direct = Path(arg).expanduser()
    if direct.is_dir():
        return direct.resolve()

    aliases = load_aliases(registry)
    name = str(arg)
    if name in aliases:
        target = Path(aliases[name]).expanduser()
        if not target.is_dir():
            raise CommandError(
                f"L'alias « {name} » pointe vers un répertoire inexistant : {target}")
        return target.resolve()

    known = ", ".join(sorted(aliases)) if aliases else "aucun alias enregistré"
    raise CommandError(
        f"Le projet n'existe pas : {name}\n"
        f"Alias disponibles : {known}\n"
        f"Ajoutez-en un : boilersuit alias add <nom> <chemin>")


def add_alias(name: str, target: str | Path, registry: Path | None = None) -> Path:
    """Ajoute ou remplace un alias. Rend le chemin enregistré (résolu).

    Le chemin cible doit exister : une faute de frappe serait découverte trop
    tard, à la première résolution.
    """
    if not NAME_RE.match(name):
        raise CommandError(
            f"Nom d'alias invalide : {name} "
            f"(attendu : lettres, chiffres, . _ -, sans / ni - initial)")
    path = Path(target).expanduser()
    if not path.is_dir():
        raise CommandError(f"Le chemin n'existe pas : {target}")
    aliases = load_aliases(registry)
    aliases[name] = str(path.resolve())
    save_aliases(aliases, registry)
    return path.resolve()


def remove_alias(name: str, registry: Path | None = None) -> bool:
    """Supprime un alias. Rend False s'il n'existait pas."""
    aliases = load_aliases(registry)
    if name not in aliases:
        return False
    del aliases[name]
    save_aliases(aliases, registry)
    return True
