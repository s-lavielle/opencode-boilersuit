"""Modules, manifeste, règles et génération.

Un module (modules/<auteur>/<bibliotheque>/) porte ses MCP, ses règles,
son fragment Compose et son script d'installation image. Le nommage
suit l'amont du MCP (ex. `zereight/mcp-gitlab`) : le nom d'un module est
son chemin relatif `auteur/bibliotheque`, qui doit matcher le champ
`id:` de son module.yaml. La famille est la plus mécanique des assets :
régions générées du opencode.jsonc, copies de règles/plugins, assemblage
du AGENTS.md. Le modèle commun vit dans `assets.catalog` ; les
mécaniques de config d'instance restent ici (jsonc, regions, agents_md).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from assets.catalog import Asset, load_entries
from assets.catalog import socle_names
from assets.state import read_manifest as read_split_manifest, split_state
from assets.state import write_manifest as write_split_manifest
import plugin_config
from common.yaml import load_yaml_file

from .agents_md import remove_loaded_rules
from .jsonc import jsonc_to_json, load_jsonc
from .regions import ensure_mcp_region, ensure_rules_region, strip_legacy_rule_entries

MANIFEST = "modules.yaml"
CFG = "opencode.jsonc"

TITLE = "# Modules actifs pour cette instance."
HINT = "# Géré par `boilersuit module enable|disable` — ne pas éditer à la main."


# ------------------------------------------------------------- modules


class Module(Asset):
    kind = "module"

    def __init__(self, root: Path, name: str, source: str = ""):
        super().__init__(root, name, source)
        self.dir = root / name
        meta = load_yaml_file(self.dir / "module.yaml") or {}
        # Le nom (chemin `auteur/bibliotheque`) est l'identifiant du
        # module partout (manifestes, chemins d'instance) : `id:` doit le
        # suivre, sans quoi le module est mal nommé quelque part.
        declared = str(meta.get("id") or "")
        if declared and declared != name:
            raise ValueError(
                f"module {name} : id: {declared!r} ne suit pas le nommage "
                f"auteur/bibliotheque (attendu: {name!r})")
        self.load_meta(meta, "module", self.dir / "module.yaml")
        self.rules = [str(r) for r in (meta.get("rules") or [])]
        self.image = str(meta.get("image") or "") or None
        self.compose = str(meta.get("compose") or "") or None
        self.plugins = [str(p) for p in (meta.get("plugins") or [])]
        req = meta.get("requires") or {}
        self.requires_env = [str(e) for e in (req.get("env") or [])]
        self.requires_files = [str(f) for f in (req.get("host_files") or [])]
        self.requires_bins = [str(b) for b in (req.get("binaries") or [])]

    @property
    def location(self) -> Path:
        return self.dir

    @property
    def servers(self) -> dict:
        return load_jsonc(self.dir / "mcp.jsonc")

    @property
    def compose_file(self) -> Path | None:
        p = self.dir / self.compose if self.compose else None
        return p if p and p.is_file() else None

    @property
    def install_file(self) -> Path | None:
        p = self.dir / self.image if self.image else None
        return p if p and p.is_file() else None


def _names(root: Path) -> list[str]:
    """Noms des modules : chemins relatifs `auteur/bibliotheque` (profondeur 2)."""
    return sorted(d.relative_to(root).as_posix() for d in root.glob("*/*")
                  if d.is_dir() and (d / "module.yaml").is_file())


def load_modules(roots) -> dict[str, Module]:
    """Modules du catalogue : répertoires portant un module.yaml.

    `roots` : répertoire seul, valeurs « id=chemin », ou paires
    (id, répertoire) — voir common/sources.py.
    """
    return load_entries(roots, _names, Module, "module")


# ------------------------------------------------------------ manifeste


def read_manifest(config_dir: Path) -> tuple[list[str], list[str]] | None:
    """(enabled, disabled), ou None si pas de manifeste (migration).

    Format historique (liste plate `active:`) accepté à la lecture : lu
    comme `enabled` — le socle s'y ajoute dans `effective_active`, et la
    première écriture bascule au format `enabled`/`disabled`.
    """
    path = config_dir / MANIFEST
    if not path.is_file():
        return None
    data = load_yaml_file(path) or {}
    if "active" in data and "enabled" not in data:
        return [str(n) for n in (data.get("active") or [])], []
    return read_split_manifest(config_dir, MANIFEST)


def has_manifest(config_dir: Path | None) -> bool:
    return config_dir is not None and read_manifest(config_dir) is not None


def write_manifest(config_dir: Path, modules: dict[str, Module], state_set: set[str]) -> None:
    """Écrit l'état voulu, éclaté en optionnels actifs / socle retiré."""
    enabled, disabled = split_state(modules, state_set)
    write_split_manifest(config_dir, MANIFEST, TITLE, HINT, enabled, disabled)


def infer_active(config_dir: Path, modules: dict[str, Module]) -> list[str]:
    """Déduit les modules actifs depuis les serveurs du opencode.jsonc."""
    path = config_dir / CFG
    if not path.is_file():
        return []
    try:
        data = json.loads(jsonc_to_json(path.read_text()))
    except json.JSONDecodeError:
        return []
    servers = set((data.get("mcp") or {}).get("servers") or {})
    active = []
    for name, mod in modules.items():
        mod_servers = set(mod.servers)
        if mod_servers and mod_servers <= servers:
            active.append(name)
    return active


# ---------------------------------------------------------------- règles


def rules_targets(mod: Module) -> list[str]:
    """Chemins ~/… visés dans instructions pour les règles du module."""
    return [f"~/.config/opencode/modules/{mod.name}/{r}" for r in mod.rules]


def plugins_targets(mod: Module) -> list[str]:
    """Chemins relatifs au config-dir visés dans `plugins` pour le module."""
    return [f"./modules/{mod.name}/{p}" for p in mod.plugins]


def sync_rules(config_dir: Path, modules: dict[str, Module], active: list[str]) -> None:
    """Copie règles et plugins des modules actifs, retire ceux des inactifs.

    Retire aussi les copies orphelines : un répertoire de
    `config_dir/modules/` qui ne correspond à aucun module du catalogue
    est un reste de migration (ancienne topologie à plat, module retiré
    du catalogue) — plus référencé par rien (les entrées `instructions`
    sont régénérées), mais laissé en place il encombre la config de
    l'instance et trompe sa lecture.
    """
    base = config_dir / "modules"
    wanted = set(active)
    for name, mod in modules.items():
        dest = base / name
        if name in wanted:
            for r in mod.rules:
                src = mod.dir / r
                if src.is_file():
                    (dest / "rules").mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dest / "rules" / src.name)
            for p in mod.plugins:
                src = mod.dir / p
                if src.is_dir():
                    # Copie propre : les fichiers retirés du plugin disparaissent
                    # aussi de l'instance.
                    if (dest / p).is_dir():
                        shutil.rmtree(dest / p)
                    shutil.copytree(src, dest / p)
                elif src.is_file():
                    (dest / p).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dest / p)
        elif dest.is_dir():
            shutil.rmtree(dest)
            # Nommage auteur/bibliotheque : retirer aussi le répertoire
            # d'auteur devenu vide, sinon l'instance garde des coquilles.
            if dest.parent != base and not any(dest.parent.iterdir()):
                dest.parent.rmdir()
    _prune_orphans(base, modules)


def _prune_orphans(base: Path, modules: dict[str, Module]) -> None:
    """Retire les répertoires de modules absents du catalogue (fonds de tiroir).

    Balayage du nommage (`auteur/bibliotheque`) : hors des chemins portés
    par le catalogue, tout répertoire est retiré, et les répertoires
    d'auteur devenus vides avec. Un chemin qui est un module du catalogue
    n'est jamais descendu : son contenu (`rules/`, `plugin/`) est géré par
    la boucle principale de `sync_rules`.
    """
    if not base.is_dir():
        return
    names = {tuple(name.split("/")) for name in modules}
    segments = {parts[:i] for parts in names for i in range(1, len(parts))}

    def walk(dirpath: Path, prefix: tuple[str, ...]) -> None:
        for child in sorted(dirpath.iterdir()):
            if not child.is_dir():
                continue
            sub = prefix + (child.name,)
            if sub in names:
                continue
            if sub in segments:
                walk(child, sub)
            else:
                shutil.rmtree(child)
        if prefix and not any(dirpath.iterdir()):
            dirpath.rmdir()

    walk(base, ())


# --------------------------------------------------------------- état


def effective_active(config_dir: Path | None, modules: dict[str, Module]) -> list[str]:
    """Modules actifs : (socle ∪ enabled) − disabled, ou état inféré sans manifeste.

    Le socle (`default: true`) est activé **en permanence** : il rejoint
    l'état même sur une instance déjà initialisée, sauf désactivation
    explicite avec `--force` (trace dans `disabled`, stable).
    """
    if config_dir is None:
        return []
    manifest = read_manifest(config_dir)
    if manifest is None:
        return sorted(set(infer_active(config_dir, modules)) | socle_names(modules))
    enabled, disabled = manifest
    return sorted((socle_names(modules) | set(enabled)) - set(disabled))


def generated_config(modules: dict[str, Module], active: list[str]) -> dict:
    """Couche générée des modules actifs, pour la résolution de config.

    Calculée en mémoire (aucun fichier de couche) : `config_resolve` la
    fusionne entre la base et la surcharge. Les tableaux utilisent
    `$append` : la couche complète la base, jamais ne l'efface.
    """
    servers: dict = {}
    plugins: list = plugin_config.plugin_entries()
    rules: list[str] = []
    for name in active:
        if name not in modules:
            # Hors catalogue : rien à générer, jamais modifié.
            continue
        mod = modules[name]
        servers.update(mod.servers)
        plugins.extend(plugins_targets(mod))
        rules += [
            f"~/.config/opencode/modules/{name}/rules/{Path(r).name}"
            for r in mod.rules
        ]
    return {
        "mcp": {"servers": servers},
        "plugins": {"$append": plugins},
        "instructions": {"$append": rules},
    }


def generate(config_dir: Path, modules: dict[str, Module], active: list[str]) -> Path:
    path = config_dir / CFG
    if not path.is_file():
        # Instance non initialisée : rien à régénérer (copies seules).
        sync_rules(config_dir, modules, active)
        plugin_config.install(config_dir)
        return path
    text = path.read_text()
    servers: dict = {}
    # Les règles des modules sont livrées par le champ `instructions` du
    # opencode.jsonc (région `module-rules`), depuis les copies de
    # l'instance (`<config-dir>/modules/<id>/rules/…`, voir sync_rules).
    # C'est le canal du socle : l'outillage complet passe par les entrées
    # de profil (plugin `profiles`), absent ici.
    rules: list[str] = []
    # Plugins cœur (plugins/ du dépôt, socle) puis plugins de modules.
    # Entrées mixtes : chemin, ou [chemin, options] pour le vocabulaire
    # d'affichage de session-info (plugin agnostique).
    plugins: list = plugin_config.plugin_entries()
    for name in active:
        if name not in modules:
            # Hors catalogue : rien à générer, jamais modifié.
            continue
        mod = modules[name]
        servers.update(mod.servers)
        plugins.extend(plugins_targets(mod))
        rules += [
            f"~/.config/opencode/modules/{name}/rules/{Path(r).name}"
            for r in mod.rules
        ]
    text = ensure_mcp_region(text, servers, plugins)
    text = ensure_rules_region(text, rules)
    # Les règles de modules ne doivent jamais être chargées deux fois :
    # les entrées legacy pointant vers rules/<fichier> sont retirées.
    owned = {Path(r).name for mod in modules.values() for r in mod.rules}
    text = strip_legacy_rule_entries(text, owned)
    path.write_text(text)
    sync_rules(config_dir, modules, active)
    plugin_config.install(config_dir)
    # Rétroaction : retirer toute région `loaded-rules` résiduelle du
    # AGENTS.md — le canal de chargement est `instructions` (assemblage
    # supprimé le 2026-11-28, double injection constatée en session).
    remove_loaded_rules(config_dir)
    return path


def post_action(mod: Module) -> str:
    """Ce que l'activation du module implique après la régénération de la config.

    Dérivé de module.yaml : `image` impose un rebuild de l'image puis un
    restart, `compose` un restart (fragment fusionné à l'exécution) ;
    les variables et fichiers hôte attendus demandent des prérequis à
    fournir (les binaires déclarés sont installés dans l'image, couverts
    par le rebuild)."""
    tokens: list[str] = []
    if mod.install_file:
        tokens += ["rebuild image", "restart"]
    if mod.compose_file:
        tokens.append("restart")
    if mod.requires_env or mod.requires_files:
        tokens.append("prérequis")
    deduped = [t for i, t in enumerate(tokens) if t not in tokens[:i]]
    return ", ".join(deduped) if deduped else "—"
