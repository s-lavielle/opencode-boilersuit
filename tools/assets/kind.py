"""Protocole des familles d'assets.

Une famille — règle, skill, module, fragment de contexte — implémente
ce protocole : charger son catalogue, calculer son état, installer ou
générer ses artefacts, fournir ses libellés. La commande unique
(`assets/cli.py`) ne connaît que ce contrat.

Attributs de libellés attendus par la CLI :
- `key` (« rule », valeur de --type), `label` (« règle »), `plural`,
  `title` (« Règle », en-tête d'info), `caption_active`
  (« Règles actives »), `none_word` (« (aucune) »), `unknown_one` /
  `unknown_many` (« règle inconnue » / « règle(s) inconnue(s) »),
  `no_manifest_note` (« [sans manifeste : …] ») ;
- `attr` : l'attribut de `Snapshot` qui porte le catalogue (« rules »…).
"""

from __future__ import annotations

from pathlib import Path

from deps.graph import fmt


class Kind:
    """Contrat d'une famille d'assets. Voir la docstring du module."""

    key = ""
    label = ""
    plural = ""
    title = ""
    caption_active = ""
    none_word = "(aucun)"
    unknown_one = ""
    unknown_many = ""
    no_manifest_note = ""
    attr = ""

    # ------------------------------------------------------------ catalogue

    def load(self, roots) -> dict:
        """Catalogue multi-sources : nom -> asset."""
        raise NotImplementedError

    # ---------------------------------------------------------------- état

    def effective_state(self, config_dir: Path | None, items) -> set[str]:
        """Noms actifs de l'instance : (socle ∪ enabled) − disabled."""
        raise NotImplementedError

    def has_manifest(self, config_dir: Path | None) -> bool:
        """True si l'instance porte un manifeste explicite."""
        raise NotImplementedError

    def installed(self, config_dir: Path | None) -> set[str] | None:
        """Noms copiés dans l'instance (hors catalogue possible) ;
        None pour les familles sans copie installée."""
        raise NotImplementedError

    def write_state(self, config_dir: Path, items, state: set[str]) -> None:
        """Écrit le manifeste de l'instance pour cet état voulu."""
        raise NotImplementedError

    # ------------------------------------------------- synchro / génération

    def generate(self, config_dir: Path, items, state: set[str],
                 actives: dict[str, set[str]]) -> dict:
        """Synchronise les copies et les artefacts. Rapport normalisé :
        {active, pending, warnings, notes}."""
        raise NotImplementedError

    # ------------------------------------------------------------ affichage

    def note(self, item, snap) -> str:
        """Colonne NOTES du tableau (spécifique à la famille)."""
        return "—"

    def info_lines(self, item, snap) -> list[str]:
        """Lignes de détail de `info`, après les champs communs."""
        return []

    def check(self, snap) -> dict:
        """Diagnostic : {lines, problems, pending}."""
        raise NotImplementedError

    # ------------------------------------------------------------- libellés

    def items(self, snap) -> dict:
        """Catalogue de la snapshot pour cette famille."""
        return getattr(snap, self.attr)

    def pending_map(self, snap) -> dict:
        """En attente de la famille : nom -> causes (dépendances non
        satisfaites). Même calcul que l'installation (`assets.sync`)."""
        from .sync import installable

        _, pending = installable(self.key, self.items(snap),
                                 snap.wanted[self.key], snap.present)
        return pending

    def unknown_msg(self, names: list[str]) -> str:
        if len(names) == 1:
            return f"{self.unknown_one} : {names[0]}"
        return f"{self.unknown_many} : {', '.join(names)}"

    def active_line(self, names: list[str]) -> str:
        return f"{self.caption_active} : " + (", ".join(names) if names else self.none_word)


def check_state(kind: Kind, snap) -> dict:
    """Diagnostic commun d'une famille : état des actifs voulus.

    Les dépendances manquantes sont informatives (« en attente »). Sans
    projet, le catalogue entier est passé en revue.
    """
    items = kind.items(snap)
    scope = snap.wanted[kind.key] if snap.config_dir else items
    pending = kind.pending_map(snap) if snap.config_dir else {}
    lines = []
    for name in sorted(n for n in scope if n in items):
        node = fmt((kind.key, name))
        if name in pending:
            lines.append(f"EN ATTENTE {node} : nécessite : {', '.join(pending[name])}")
        else:
            lines.append(f"OK {node}")
    return {"lines": lines, "problems": 0, "pending": pending}


class Unknown(Exception):
    """Nom absent des familles sélectionnées."""

    def __init__(self, name: str):
        self.name = name
        super().__init__(name)


class Ambiguous(Exception):
    """Nom présent dans plusieurs familles : préciser --type."""

    def __init__(self, name: str, kinds: list[Kind]):
        self.name = name
        self.kinds = kinds
        super().__init__(
            f"nom ambigu : {name} ("
            + ", ".join(k.key for k in kinds)
            + ") — préciser --type")


def resolve_name(kinds: list[Kind], catalogs: dict[str, dict], name: str):
    """(famille, asset) portant `name` parmi les familles sélectionnées.

    `catalogs` indexe les catalogues par clé de famille. Lève `Unknown`
    (nom inconnu) ou `Ambiguous` (préciser --type).
    """
    found = [(k, catalogs[k.key][name]) for k in kinds if name in catalogs[k.key]]
    if not found:
        raise Unknown(name)
    if len(found) > 1:
        raise Ambiguous(name, [k for k, _ in found])
    return found[0]
