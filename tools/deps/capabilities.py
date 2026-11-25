"""Compétences (« capabilities ») : dictionnaire et relations de couverture.

Modèle « compétences » (décision 2026-11-24, voir
agent/knowledge/project/systeme-dependances.md) :

- une **compétence** est une étiquette de catégorie fonctionnelle
  (`forge`, `mailer`, `agenda`) — pas un contrat, pas de grammaire ;
- un **fournisseur** (module) déclare les compétences qu'il couvre
  (clé `capabilities`, une ou plusieurs) ;
- un **consommateur** (profil, règle, skill) demande des compétences
  (clé `depends.capabilities`), jamais un nom de module ;
- deux modules couvrant la même compétence sont des **alternatives** :
  jamais activés ensemble — l'activation d'un second propose une
  substitution motivée (jamais de refus nu, jamais de remplacement
  silencieux).

Le dictionnaire (`capabilities.yaml`, un par source — racine du dépôt et
entreprise/) porte nom + description et fait foi pour les noms : une
compétence déclarée hors dictionnaire est refusée à la lecture du
catalogue (faute de frappe). Une entrée se crée quand un consommateur
ou un fournisseur en a besoin.

Vocabulaire des clés YAML : `capabilities` (fourniture),
`depends.capabilities` (demande) — voir `parse_capabilities`,
`parse_depends_capabilities`.
"""

from __future__ import annotations

from pathlib import Path

from common.sources import SourceError, as_sources

# Nom du fichier dictionnaire, par source (racine du dépôt, entreprise/).
FILENAME = "capabilities.yaml"

# Clé pseudo-famille portant les compétences couvertes dans les ensembles
# `present`/`actives` : la satisfaction est « un fournisseur actif suffit »
# (OU), contrairement aux dépendances de graphe (ET).
COVERED_KEY = "capabilities"


class CapabilityError(SourceError):
    """Dictionnaire ou déclaration de compétence invalide."""


# ------------------------------------------------------------- lecture


def load_dictionary(roots=None) -> dict[str, str]:
    """Compétences connues {nom: description}, toutes sources confondues.

    Même contrat de `roots` que `profile_config.load_profiles` : fichier
    `capabilities.yaml` seul, répertoire le contenant, valeurs
    « id=chemin », ou paires (id, chemin). Un homonyme entre sources est
    fusionné si la description est identique, refusé sinon : les noms de
    compétence sont globaux (décision 2026-11-24).
    """
    from project_settings import load_yaml_file

    out: dict[str, str] = {}
    for _sid, root in as_sources(roots):
        path = Path(root)
        if path.is_dir():
            path = path / FILENAME
        if not path.is_file():
            continue
        data = load_yaml_file(path) or {}
        caps = data.get("capabilities") or {}
        if not isinstance(caps, dict):
            raise CapabilityError(
                f"{path}: `capabilities` invalide (attendu : mapping)")
        for name, desc in caps.items():
            name, desc = str(name), str(desc or "")
            if name in out and out[name] != desc:
                raise CapabilityError(
                    f"compétence {name} décrite différemment dans deux "
                    f"sources ({out[name]!r} et {desc!r})")
            out.setdefault(name, desc)
    return out


def dictionary_sources(modules_sources) -> list[tuple[str, Path]]:
    """Racines de sources du dictionnaire : parents des catalogues modules.

    Convention des sources (`common/sources.py`) : le catalogue d'une
    famille est `<source>/modules`, le dictionnaire vit à la racine de
    la source (`<source>/capabilities.yaml`), comme `profiles.yaml`.
    """
    return [(sid, Path(root).parent) for sid, root in as_sources(modules_sources)]


# ------------------------------------------------------------ déclaration


def _names(raw, label: str, key: str) -> list[str]:
    """Liste de noms normalisée ; forme invalide = CapabilityError."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise CapabilityError(
            f"{label}: `{key}` invalide (attendu : liste en forme bloc)")
    return [str(n) for n in raw]


def parse_capabilities(meta: dict, label: str) -> list[str]:
    """Compétences fournies par un asset (clé `capabilities`)."""
    return _names(meta.get("capabilities"), label, "capabilities")


def parse_depends_capabilities(meta: dict, label: str) -> list[str]:
    """Compétences demandées par un asset (clé `depends.capabilities`)."""
    raw = meta.get("depends")
    if isinstance(raw, dict):
        return _names(raw.get("capabilities"), label, "depends.capabilities")
    return []


def check_declared(dictionary: dict[str, str], names, label: str) -> None:
    """Refuse une compétence absente du dictionnaire (faute de frappe)."""
    unknown = sorted({n for n in names if n not in dictionary})
    if unknown:
        known = ", ".join(sorted(dictionary)) if dictionary else "vide"
        raise CapabilityError(
            f"{label}: compétence(s) inconnue(s) : {', '.join(unknown)} "
            f"(dictionnaire : {known})")


# ------------------------------------------------------ fournisseurs


def providers_map(items: dict) -> dict[str, set[str]]:
    """Compétence -> noms des fournisseurs déclarés (parmi `items`)."""
    out: dict[str, set[str]] = {}
    for name, item in items.items():
        for cap in getattr(item, "capabilities", None) or []:
            out.setdefault(cap, set()).add(name)
    return out


def covered(items: dict, active: set[str]) -> set[str]:
    """Compétences couvertes : fournisseur déclaré et actif."""
    act = set(active)
    return {cap for cap, names in providers_map(items).items() if names & act}


def fmt_capability(cap: str, providers: set[str] | None = None) -> str:
    """Étiquette lisible d'une demande : « compétence forge (fournisseurs : …) »."""
    if providers is None:
        return f"compétence {cap}"
    if not providers:
        return f"compétence {cap} (aucun fournisseur au catalogue)"
    return f"compétence {cap} (fournisseurs : {', '.join(sorted(providers))})"


def check_enable(nodes, graph, snap) -> None:
    """Refus actionnable si une compétence demandée n'est pas couverte.

    Appelée avant toute mutation (comme `plan_enable`) : le message
    liste les fournisseurs du catalogue et la commande pour en activer
    un. Une compétence sans fournisseur reste « en attente » côté
    installation — mais bloque l'activation explicite, qui serait
    vaine.
    """
    from .graph import DepError

    active = set(snap.present.get("module", set()))
    providers = providers_map(snap.modules)
    for node in sorted(nodes):
        needs = [c for c in graph.capability_needs(node)
                 if not (providers.get(c, set()) & active)]
        if needs:
            details = ", ".join(
                fmt_capability(c, providers.get(c, set())) for c in needs)
            raise DepError(
                f"refus : {node[1]} nécessite {details}"
                " — activer un fournisseur "
                "(`./boilersuit asset enable <projet> <compétence>`)")


# ------------------------------------------------------ exclusivité


def provider_choices(cap: str, snap) -> list[str]:
    """Modules du catalogue fournissant la compétence `cap` (triés)."""
    return sorted(n for n in snap.providers.get(cap, set()) if n in snap.modules)


def conflicts(snap, module_name: str) -> list[tuple[str, set[str]]]:
    """(autre module actif, compétences partagées) pour un module à activer.

    Deux modules couvrant la même compétence sont des **alternatives**
    (décision 2026-11-24) : leur coexistence n'est jamais silencieuse.
    """
    mod = snap.modules.get(module_name)
    if mod is None or not mod.capabilities:
        return []
    out: list[tuple[str, set[str]]] = []
    for name in sorted(set(snap.wanted.get("module", set())) - {module_name}):
        other = snap.modules.get(name)
        if other is None:
            continue
        shared = set(mod.capabilities) & set(other.capabilities)
        if shared:
            out.append((name, shared))
    return out


def impact_lines(snap, old: str, new: str) -> list[str]:
    """Ce que la substitution de `old` par `new` laisse à découvert.

    Chaque compétence de `old` non couverte par `new` est dite couverte
    par les modules restants, ou « sans fournisseur actif » — le mot
    d'ordre est de le dire avant de remplacer (jamais de perte cachée).
    """
    old_caps = set(snap.modules[old].capabilities)
    new_caps = set(snap.modules[new].capabilities)
    remaining = set(snap.wanted.get("module", set())) - {old, new}
    lines = []
    for cap in sorted(old_caps - new_caps):
        covering = sorted(n for n in remaining
                          if n in snap.modules
                          and cap in set(snap.modules[n].capabilities))
        if covering:
            lines.append(f"{old} couvre aussi {cap}, resté couvert par "
                         + ", ".join(covering))
        else:
            lines.append(f"{old} couvre aussi {cap}, qui resterait sans "
                         "fournisseur actif")
    return lines


def consumers_of(snap, module_name: str) -> list:
    """Consommateurs voulus nommant encore le module (`depends.modules`).

    Le modèle « compétences » supprime cette dépendance à une
    implémentation : son remplacement propose la migration du
    consommateur vers `depends.capabilities` (voir `migrate_depends`).
    """
    out = []
    for attr, key in (("modules", "module"), ("skills", "skill"),
                      ("rules", "rule"), ("settings", "settings")):
        for name, item in getattr(snap, attr).items():
            if (name in snap.wanted.get(key, set())
                    and module_name in (item.depends.get("modules") or [])):
                out.append(item)
    return out


# ---------------------------------------------------------- migration

_SUBKEY = None  # compilé à la demande (re)


def _regexes():
    global _SUBKEY
    if _SUBKEY is None:
        import re

        _SUBKEY = (
            re.compile(r"^  ([A-Za-z_][A-Za-z0-9_-]*):\s*(#.*)?$"),  # sous-clé
            re.compile(r"^    - (.+?)(\s+#.*)?$"),                   # entrée
        )
    return _SUBKEY


def _entry_name(line: str) -> str:
    """Nom d'une entrée de liste (`- nom`), guillemets retirés."""
    subkey_re, entry_re = _regexes()
    m = entry_re.match(line)
    if not m:
        return ""
    return m.group(1).strip().strip("\"'")


def _migrate_lines(lines: list[str], module_name: str, caps) -> list[str]:
    """Retire `module_name` de `depends.modules` et ajoute `caps` à
    `depends.capabilities` (forme unifiée, listes en forme bloc)."""
    subkey_re, entry_re = _regexes()
    dep = next((i for i, l in enumerate(lines)
                if l.startswith("depends:") and
                l.split(":", 1)[1].strip().split("#")[0].strip() == ""), None)
    if dep is None:
        raise CapabilityError(
            "aucun bloc `depends:` exploitable — migration manuelle requise")
    end = dep + 1
    while end < len(lines) and (not lines[end].strip()
                                or lines[end][0].isspace()):
        end += 1
    block = lines[dep + 1:end]

    out_block: list[str] = []
    removed = False
    i = 0
    while i < len(block):
        line = block[i]
        m = subkey_re.match(line)
        if m and m.group(1) == "modules":
            out_block.append(line)
            i += 1
            while i < len(block) and entry_re.match(block[i]):
                if _entry_name(block[i]) == module_name:
                    removed = True
                else:
                    out_block.append(block[i])
                i += 1
            continue
        out_block.append(line)
        i += 1
    if not removed:
        raise CapabilityError(
            f"`depends.modules` ne nomme pas {module_name} — "
            "migration manuelle requise")

    # `depends.capabilities` : ajout des compétences manquantes.
    present_caps: set[str] = set()
    caps_idx: int | None = None
    entries_end = 0
    in_caps = False
    for i, line in enumerate(out_block):
        m = subkey_re.match(line)
        if m:
            in_caps = m.group(1) == "capabilities"
            if in_caps:
                caps_idx = i
                entries_end = i + 1
            continue
        if in_caps and entry_re.match(line):
            present_caps.add(_entry_name(line))
            entries_end = i + 1
        elif in_caps and line.strip():
            in_caps = False
    missing = [c for c in caps if c not in present_caps]
    if missing:
        new_entries = [f"    - {c}" for c in missing]
        if caps_idx is not None:
            out_block[entries_end:entries_end] = new_entries
        else:
            out_block = ["  capabilities:"] + new_entries + out_block
    return lines[:dep + 1] + out_block + lines[end:]


def migrate_depends(asset, module_name: str, caps) -> None:
    """Passe un consommateur de `depends.modules` à `depends.capabilities`.

    Édition ciblée du fichier de métadonnées (forme unifiée `depends:` ;
    les formes historiques renvoient une erreur « migration manuelle »).
    Le texte est **re-parsé avant écriture** : si le résultat ne se relit
    pas comme attendu, rien n'est écrit — jamais de fichier laissé à
    moitié migré.
    """
    from project_settings.yaml import parse_yaml

    path = asset.meta_file
    if path is None or not path.is_file():
        raise CapabilityError(
            f"{asset.kind} {asset.name} : "
            "fichier de métadonnées introuvable — migration manuelle requise")
    text = path.read_text()
    lines = text.splitlines()
    start, end = 0, len(lines)
    if asset.kind == "rule":
        # Frontmatter YAML : le reste du fichier est intact.
        if not text.startswith("---"):
            raise CapabilityError(
                f"règle {asset.name} : sans frontmatter — migration manuelle")
        end = next((i for i in range(1, len(lines)) if lines[i].startswith("---")),
                   -1)
        if end == -1:
            raise CapabilityError(
                f"règle {asset.name} : frontmatter non fermé — migration manuelle")
        start = 1
    try:
        new_lines = _migrate_lines(lines[start:end], module_name, caps)
    except CapabilityError as exc:
        raise CapabilityError(f"{asset.kind} {asset.name}: {exc}") from None
    rebuilt = lines[:start] + new_lines + lines[end:]
    # Contrôle avant écriture : le texte doit se relire comme attendu.
    check_text = "\n".join(new_lines)
    try:
        meta = parse_yaml(check_text) or {}
    except Exception:
        raise CapabilityError(
            f"{asset.kind} {asset.name} : migration non concluante — "
            "reprendre à la main") from None
    depends = meta.get("depends") or {}
    if (module_name in (depends.get("modules") or [])
            or not set(caps) <= set(depends.get("capabilities") or [])):
        raise CapabilityError(
            f"{asset.kind} {asset.name} : migration non concluante — "
            "reprendre à la main")
    path.write_text("\n".join(rebuilt) + ("\n" if text.endswith("\n") else ""))
