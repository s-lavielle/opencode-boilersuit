"""Plugins cœur du dépôt (`plugins/<nom>/`) et leur installation.

Le socle en porte trois, installés dans chaque instance par `sync` :

- `session-info` — volet « Informations de session » ;
- `session-tabs` — onglets de sessions ;
- `session-status-to-title` — statut de session dans le titre.

Le tableau `plugins` du `opencode.jsonc` de l'instance les référence
(écrit statiquement dans le template `config/opencode.jsonc`) ; ce
module copie les fichiers et purge les orphelins. Un outil
d'extension (couture `config.d/hooks/post-sync`) peut compléter cette
liste s'il apporte ses propres plugins.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from common.console import info
from common.paths import REPO_ROOT

PLUGINS_DIR = REPO_ROOT / "plugins"
SUBDIR = "plugins"

# Artefacts générés par un outil d'extension : préservés par la copie
# propre (ils appartiennent à la génération de données, pas au plugin).
GENERATED = ("data.json", "data")

# Exclus de la copie : sources de build et dépendances JS de la partie
# GUI (`gui-src/` construit le bundle `gui-experimental.cjs`, copié lui
# comme le reste du plugin).
COPY_IGNORE = ("gui-src", "node_modules")


def core_plugin_names(plugins_dir: Path | None = None) -> list[str]:
    """Plugins cœur du dépôt : sous-répertoires de plugins/, triés."""
    base = PLUGINS_DIR if plugins_dir is None else plugins_dir
    if not base.is_dir():
        return []
    return sorted(p.name for p in base.iterdir() if p.is_dir())


# Vocabulaire d'affichage du volet « Informations de session » (plugin
# `session-info`, agnostique) : sections ordonnées et libellés déclarés
# ici, côté instance.
SESSION_INFO_SECTIONS = [
    "session", "git", "ticket", "blocage", "autres",
]
SESSION_INFO_LABELS = {
    "session": "Session",
    "git": "Git",
    "ticket": "Tickets",
    "blocage": "Blocages",
    "autres": "Autres",
}


def plugin_entries(plugins_dir: Path | None = None) -> list:
    """Entrées du tableau `plugins` : chemins, options pour session-info.

    Une entrée est un chemin (string) ou un objet {"package", "options"} —
    la seule forme qui transmette des options au plugin (la doc V2
    d'OpenCode : un couple [chemin, options] n'est pas reconnu, l'option
    n'arrive jamais dans `ctx.options`). Seul `session-info` porte des
    options : son vocabulaire d'affichage.
    """
    entries: list = []
    for name in core_plugin_names(plugins_dir):
        path = f"./{SUBDIR}/{name}"
        if name == "session-info":
            entries.append({
                "package": path,
                "options": {
                    "sections": SESSION_INFO_SECTIONS,
                    "labels": SESSION_INFO_LABELS,
                },
            })
        else:
            entries.append(path)
    return entries


def install(config_dir: Path, plugins_dir: Path | None = None) -> list[str]:
    """Copie les plugins cœur dans l'instance ; renvoie les noms installés.

    Copie propre (rmtree + copytree) : les fichiers retirés du plugin
    disparaissent de l'instance. Les artefacts générés (`data.json`,
    `data/`) sont mis à l'abri puis restaurés. Les répertoires
    `<config-dir>/plugins/` **absents du catalogue sont purgés** et
    signalés : OpenCode auto-découvre tout ce répertoire, un orphelin y
    reste chargé et se bat avec le plugin courant. Conséquence : ce
    répertoire est **géré** ; un plugin personnel y déposé disparaît à
    la synchro (signalé) — il doit vivre dans `plugins/` du dépôt.
    """
    base = PLUGINS_DIR if plugins_dir is None else plugins_dir
    dest_root = Path(config_dir) / SUBDIR
    names = core_plugin_names(base)
    for name in names:
        src = base / name
        dest = dest_root / name
        saved: Path | None = None
        if dest.is_dir():
            keeps = [dest / k for k in GENERATED if (dest / k).exists()]
            if keeps:
                saved = Path(tempfile.mkdtemp())
                for p in keeps:
                    shutil.move(str(p), str(saved / p.name))
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns(*COPY_IGNORE))
        if saved is not None:
            for p in saved.iterdir():
                shutil.move(str(p), str(dest / p.name))
            saved.rmdir()
    if dest_root.is_dir():
        for child in sorted(dest_root.iterdir()):
            if child.is_dir() and child.name not in names:
                shutil.rmtree(child)
                info(f"plugin orphelin purgé : {child.name} (absent du catalogue)")
    return names
