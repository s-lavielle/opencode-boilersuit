"""Plugins cœur du dépôt (`plugins/<nom>/`) et leur installation.

Un plugin cœur est expédié avec le dépôt et installé sur **toute**
instance (socle) : il n'y a ni manifeste ni activation par projet.
Contraste avec les **plugins de modules** (`modules/<auteur>/<bibliotheque>/module.yaml`,
champ `plugins`), qui suivent l'activation de leur module.

- `targets()` : chemins relatifs au config-dir inscrits dans le tableau
  `plugins` du `opencode.jsonc` (écrit par `module_config.model.generate`,
  seul écrivain de la région) ;
- `install(config_dir)` : copie propre de `plugins/<nom>/` vers
  `<config-dir>/plugins/<nom>/` (copie propre : les fichiers retirés du
  plugin disparaissent aussi de l'instance) — et **purge des orphelins** :
  tout répertoire de `<config-dir>/plugins/` absent du catalogue est
  retiré et signalé.

Ordre : `install` puis génération des données reste la bonne pratique,
mais les artefacts générés (`GENERATED`) survivent aux recopies —
régénérer la config (ex. `module generate`) n'efface plus les données
d'un autre outillage.

Placement dans la pile d'imports : ce paquet n'importe que `common` —
chacun peut l'importer.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from common.console import info
from common.paths import PLUGINS_DIR

SUBDIR = "plugins"

# Artefacts générés (profile generate) : préservés par la copie propre.
# Ils appartiennent à la génération de données, pas au code du plugin.
GENERATED = ("data.json", "data")

# Exclus de la copie d'installation : sources de build et dépendances
# JS de la partie GUI des plugins (`gui-src/` construit le bundle
# `gui-experimental.cjs`, copié lui comme le reste du plugin).
COPY_IGNORE = ("gui-src", "node_modules")


def core_plugin_names(plugins_dir: Path | None = None) -> list[str]:
    """Plugins cœur du dépôt : sous-répertoires de plugins/, triés."""
    base = PLUGINS_DIR if plugins_dir is None else plugins_dir
    if not base.is_dir():
        return []
    return sorted(p.name for p in base.iterdir() if p.is_dir())


def targets(plugins_dir: Path | None = None) -> list[str]:
    """Chemins relatifs au config-dir pour le tableau `plugins`."""
    return [f"./{SUBDIR}/{name}" for name in core_plugin_names(plugins_dir)]


# Vocabulaire d'affichage du volet « Informations de session » (plugin
# `session-info`, agnostique) : sections ordonnées et libellés déclarés
# ici, côté instance. La nature des données (clés, états) vit dans les
# règles (`rules/info-session.md`), pas dans le plugin.
#
# Deux niveaux (règle `info-session.md`) : les sections prioritaires
# (session, git, ticket, blocage) portent l'état structuré de la
# session ; `autres`, en bout de volet, reçoit le journal et le
# secondaire. L'ordre compte : `autres` reste la dernière, jamais une
# section après elle.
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

    Copie propre (rmtree + copytree), comme pour les plugins de modules :
    les fichiers retirés du plugin disparaissent de l'instance. Les
    artefacts générés (`data.json`, `data/`) sont mis à l'abri puis
    restaurés : régénérer la config ne doit jamais effacer les données
    d'un autre outillage.

    Les répertoires `<config-dir>/plugins/` **absents du catalogue sont
    purgés** et signalés (constat 2026-12-15) : la V2 auto-découvre tout
    ce répertoire, la liste `opencode.jsonc` ne filtre rien — un orphelin
    (ex. l'ancien `ticket-question`, laissé par un renommage) y reste
    chargé et se bat avec le plugin courant. Conséquence : ce répertoire
    est **géré** ; un plugin personnel y déposé disparaît à la synchro
    (signalé) — il doit vivre dans le catalogue du dépôt.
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
