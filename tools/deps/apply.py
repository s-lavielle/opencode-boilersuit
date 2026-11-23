"""Application des plans de dépendances sur une instance.

Au sommet de la pile d'imports : les familles d'assets sont importées
en différé dans les fonctions pour ne pas créer de cycle. Un appel
écrit les manifestes des familles dont l'état voulu change, puis
ressynchronise les copies et artefacts de toutes les familles : les
éléments « en attente » débloqués par l'opération s'installent tout de
suite.
"""

from __future__ import annotations

from pathlib import Path

from .capabilities import (
    COVERED_KEY,
    check_declared,
    dictionary_sources,
    load_dictionary,
    providers_map,
)
from .graph import DepGraph, Node, fmt
from .plan import KINDS, plan_disable, plan_enable

# Ordre de resynchronisation : les familles basses d'abord, la règle en
# dernier pour que son AGENTS.md assemble une config déjà complète.
RESYNC_ORDER = ("module", "skill", "rule", "settings")


class Snapshot:
    """Catalogues, états et graphe des quatre familles d'assets."""

    def __init__(self, config_dir, modules, skills, rules, settings, wanted,
                 present, dictionary=None):
        self.config_dir = config_dir
        self.modules = modules
        self.skills = skills
        self.rules = rules
        self.settings = settings
        self.wanted = wanted    # type -> noms voulus (manifeste)
        self.present = present  # type -> noms actifs ou installés
        self.dictionary = dictionary or {}  # compétences connues {nom: description}
        self.providers = providers_map(modules)  # compétence -> fournisseurs
        devices: dict[Node, dict[str, list[str]]] = {}
        caps: dict[Node, list[str]] = {}
        for name, mod in modules.items():
            devices[("module", name)] = mod.depends
            caps[("module", name)] = mod.depends_capabilities
        for name, sk in skills.items():
            devices[("skill", name)] = sk.depends
            caps[("skill", name)] = sk.depends_capabilities
        for name, rule in rules.items():
            devices[("rule", name)] = rule.depends
            caps[("rule", name)] = rule.depends_capabilities
        for name, frag in settings.items():
            devices[("settings", name)] = frag.depends
            caps[("settings", name)] = frag.depends_capabilities
        self.graph = DepGraph(devices, capability_needs=caps)


def _devices(modules, skills, rules, settings) -> dict[Node, dict[str, list[str]]]:
    """Dépendances seules (sans capacités) — pour la fermeture des settings.

    La dérivation (project_settings.state) n'a besoin que des arêtes
    `depends` ; le graphe complet du Snapshot embarque aussi les capacités.
    """
    devices: dict[Node, dict[str, list[str]]] = {}
    for name, mod in modules.items():
        devices[("module", name)] = mod.depends
    for name, sk in skills.items():
        devices[("skill", name)] = sk.depends
    for name, rule in rules.items():
        devices[("rule", name)] = rule.depends
    for name, frag in settings.items():
        devices[("settings", name)] = frag.depends
    return devices


def load_snapshot(config_dir, modules_dir, skills_dir, rules_dir,
                  settings_dir=None, capabilities_dir=None) -> Snapshot:
    """Charge les quatre catalogues et l'état de l'instance.

    skills_dir / rules_dir / settings_dir : répertoire seul, valeurs
    « id=chemin » ou paires (id, répertoire) — catalogues multi-sources
    (common/sources). config_dir=None : catalogue seul (aucun état),
    pour les commandes sans projet (`list`, `info`).

    capabilities_dir : racines du dictionnaire de compétences ; par
    défaut, les racines de sources des modules (`<source>/
    capabilities.yaml`). Les compétences déclarées hors dictionnaire
    sont refusées à la lecture (faute de frappe).
    """
    from assets.kinds import KINDS as FAMILIES

    roots = {"module": modules_dir, "skill": skills_dir,
             "rule": rules_dir, "settings": settings_dir}
    items = {key: fam.load(roots[key]) for key, fam in FAMILIES.items()}
    modules, skills = items["module"], items["skill"]
    rules, settings = items["rule"], items["settings"]
    dictionary = load_dictionary(
        capabilities_dir or dictionary_sources(modules_dir))
    for key, catalog in items.items():
        for name, item in catalog.items():
            label = f"{key} {name}"
            check_declared(dictionary, item.capabilities, label)
            check_declared(dictionary, item.depends_capabilities, label)
    if config_dir is None:
        wanted = {kind: set() for kind in KINDS}
        return Snapshot(None, modules, skills, rules, settings, wanted,
                        {**{kind: set() for kind in KINDS}, COVERED_KEY: set()},
                        dictionary=dictionary)

    config_dir = Path(config_dir)
    # Les settings dérivent des autres familles : leur état se calcule en
    # dernier, à partir de la fermeture des actifs et des dérogations
    # (modèle dérivé, voir project_settings.state).
    from project_settings.state import (
        closure_for as settings_closure_for,
        read_manifest as settings_read_manifest,
    )

    wanted = {key: fam.effective_state(config_dir, items[key])
              for key, fam in FAMILIES.items() if key != "settings"}
    graph = DepGraph(_devices(modules, skills, rules, settings))
    asset_nodes = {(kind, name) for kind in ("module", "skill", "rule")
                   for name in wanted[kind]}
    enabled_m, disabled_m = settings_read_manifest(config_dir) or ([], [])
    closure = settings_closure_for(graph, asset_nodes, settings,
                                   enabled_m, disabled_m)
    wanted["settings"] = FAMILIES["settings"].effective_state(
        config_dir, settings, closure)
    present = _present(config_dir, items, wanted)
    return Snapshot(config_dir, modules, skills, rules, settings, wanted,
                    present, dictionary=dictionary)


def _present(config_dir, items, wanted) -> dict[str, set[str]]:
    """Ensembles actifs ou installés, par famille.

    Les familles à copies (règles, skills) voient leurs copies
    installées — y compris hors catalogue (personnelles) — ; les autres
    suivent leur état voulu. La pseudo-famille `capabilities` porte les
    compétences couvertes par les modules voulus (un fournisseur actif
    suffit — voir deps/capabilities.py).
    """
    from assets.kinds import KINDS as FAMILIES

    from .capabilities import COVERED_KEY, covered

    out: dict[str, set[str]] = {}
    for key, fam in FAMILIES.items():
        installed = fam.installed(config_dir)
        out[key] = set(installed) if installed is not None else set(wanted[key])
    out[COVERED_KEY] = covered(items.get("module", {}), out.get("module", set()))
    return out


def apply_enable(snap: Snapshot, requests: set[Node], cascade: bool,
                 substitutions=()) -> dict:
    """Active les requêtes (et, avec `--cascade`, leurs dépendances).

    `substitutions` : triplets (ancien, nouveau, compétences) validés
    avec l'utilisateur — l'ancien quitte l'état voulu en même temps que
    le nouveau y entre (exclusivité de compétence).
    """
    from .capabilities import check_enable

    # Compétences d'abord : une activation sans fournisseur actif serait
    # vaine (elle reste « en attente ») — le refus liste les candidats.
    check_enable(requests, snap.graph, snap)
    new_wanted, pulled = plan_enable(
        snap.graph, snap.wanted, snap.present, requests, cascade
    )
    replaced = {old for old, _new, _caps in substitutions}
    if replaced:
        new_wanted = {
            kind: (names - replaced if kind == "module" else names)
            for kind, names in new_wanted.items()
        }
    report = _apply(snap, new_wanted, requests, pulled=pulled,
                    note_nodes=pulled | requests)
    report["substitutions"] = list(substitutions)
    return report


def apply_disable(snap: Snapshot, requests: set[Node], cascade: bool) -> dict:
    """Désactive les requêtes (et, avec `--cascade`, leurs dépendants)."""
    new_wanted, removed = plan_disable(
        snap.graph, snap.wanted, snap.present, requests, cascade
    )
    return _apply(snap, new_wanted, requests, removed=removed)


def _apply(
    snap: Snapshot,
    new_wanted: dict[str, set[str]],
    requests: set[Node],
    pulled: set[Node] = frozenset(),
    removed: set[Node] = frozenset(),
    note_nodes: set[Node] = frozenset(),
) -> dict:
    from assets.kinds import KINDS as FAMILIES

    from project_settings.state import evolve as settings_evolve

    changed = [kind for kind in KINDS if new_wanted[kind] != snap.wanted[kind]]
    for key in changed:
        if key == "settings":
            continue  # écrit plus bas, en écarts seulement
        FAMILIES[key].write_state(snap.config_dir, _items(snap, key),
                                  new_wanted[key])

    # Settings : le manifeste ne porte que les écarts (ajouts/retraits
    # explicites), la fermeture des actifs étant dérivée. Il est ré-écrit
    # à chaque opération — les écarts redevenus dérivés sont retirés.
    asset_nodes = {(kind, name) for kind in ("module", "skill", "rule")
                   for name in new_wanted[kind]}
    # `requests` porte les deux sens : présent dans le nouvel état voulu,
    # c'est un ajout explicite ; retiré, c'est une dérogation de retrait.
    req = {name for kind, name in requests if kind == "settings"}
    adds = {name for name in req if name in new_wanted["settings"]}
    drops = (req - adds) | {
        name for kind, name in removed if kind == "settings"}
    eff = settings_evolve(snap.config_dir, _items(snap, "settings"),
                          snap.graph, asset_nodes, adds, drops)
    if eff != new_wanted["settings"]:
        if "settings" not in changed:
            changed.append("settings")
        new_wanted["settings"] = eff

    # Resynchronise copies et artefacts : les « en attente » débloqués par
    # l'opération s'installent, les sortis de l'état sont purgés.
    results = {}
    for key in RESYNC_ORDER:
        results[key] = FAMILIES[key].generate(
            snap.config_dir, _items(snap, key), new_wanted[key],
            _present(snap.config_dir, _items_all(snap), new_wanted))
    notes, build = _module_notes(snap, set(note_nodes))

    return {
        "changed": changed,
        "new_wanted": new_wanted,
        "pulled": pulled,
        "removed": removed,
        "requests": requests,
        "results": results,
        "module_notes": notes,
        "build": build,
    }


def _items(snap: Snapshot, key: str) -> dict:
    from assets.kinds import KINDS as FAMILIES

    return getattr(snap, FAMILIES[key].attr)


def _items_all(snap: Snapshot) -> dict[str, dict]:
    return {key: _items(snap, key) for key in KINDS}


def report_lines(report: dict) -> list[str]:
    """Lignes communes de rapport : tirages, cascade, notes modules, en attente."""
    lines = []
    pulled = report.get("pulled") or set()
    if pulled:
        lines.append(
            "dépendances tirées : " + ", ".join(fmt(n) for n in sorted(pulled))
        )
    removed = report.get("removed") or set()
    if removed:
        lines.append(
            "retirés en cascade : " + ", ".join(fmt(n) for n in sorted(removed))
        )
    lines += report.get("module_notes", [])
    for old, new, caps in report.get("substitutions") or []:
        lines.append(
            f"substitution : module {old} → module {new} "
            f"(compétence : {', '.join(sorted(caps))})"
        )
    if report.get("build"):
        lines.append(
            "NOTE modules avec installation image : "
            + ", ".join(report["build"])
            + " — un rebuild est nécessaire (`boilersuit build <projet>`)."
        )
    for key, result in sorted((report.get("results") or {}).items()):
        for name, causes in sorted((result.get("pending") or {}).items()):
            lines.append(f"EN ATTENTE {fmt((key, name))} : nécessite : {', '.join(causes)}")
    return lines


def _module_notes(snap: Snapshot, nodes: set[Node]) -> tuple[list[str], list[str]]:
    """(notes, modules à rebuilder) pour les modules touchés par une activation."""
    from module_config.model import post_action
    from module_config.requires import check_requires

    lines = []
    build = []
    for kind, name in sorted(nodes):
        if kind != "module" or name not in snap.modules:
            continue
        mod = snap.modules[name]
        lines.append(f"NOTE module {name} : {post_action(mod)}")
        for detail in check_requires(mod, Path.home()):
            lines.append(f"AVERTISSEMENT module {name} : {detail}")
        if mod.install_file:
            build.append(name)
    return lines, build
