#!/usr/bin/env python3
"""Tests du modèle « compétences » (tools/deps/capabilities.py).

Couvre le dictionnaire, les déclarations (`capabilities` /
`depends.capabilities`), les fournisseurs et la satisfaction « OU »
côté résolution (« en attente »). Les comportements d'exclusivité et de
substitution sont couverts par test_assets_cli.py.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from deps.capabilities import (  # noqa: E402
    COVERED_KEY,
    CapabilityError,
    check_declared,
    covered,
    dictionary_sources,
    fmt_capability,
    load_dictionary,
    parse_capabilities,
    parse_depends_capabilities,
    providers_map,
)
from deps.graph import DepGraph  # noqa: E402
from deps.plan import resolvable  # noqa: E402


def write_caps(root: Path, entries: dict[str, str]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    lines = ["capabilities:"]
    for name, desc in entries.items():
        lines.append(f"  {name}: {desc}")
    (root / "capabilities.yaml").write_text("\n".join(lines) + "\n")


class DictionnaireTest(unittest.TestCase):
    """Chargement multi-sources du dictionnaire."""

    def test_charge_un_fichier(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_caps(Path(tmp), {"forge": "Forges de code.", "mailer": "Mail."})
            self.assertEqual(
                load_dictionary(tmp),
                {"forge": "Forges de code.", "mailer": "Mail."})

    def test_fusionne_les_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_caps(root / "a", {"forge": "Forges de code."})
            write_caps(root / "b", {"agenda": "Agendas."})
            out = load_dictionary(["a=" + str(root / "a"), "b=" + str(root / "b")])
            self.assertEqual(set(out), {"forge", "agenda"})

    def test_homonyme_identique_fusionne(self):
        # Deux sources peuvent porter la même compétence à l'identique
        # (décision 2026-11-24 : noms globaux, fusion si même description).
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_caps(root / "a", {"forge": "Forges de code."})
            write_caps(root / "b", {"forge": "Forges de code."})
            out = load_dictionary(["a=" + str(root / "a"), "b=" + str(root / "b")])
            self.assertEqual(out, {"forge": "Forges de code."})

    def test_homonyme_different_refuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_caps(root / "a", {"forge": "Forges de code."})
            write_caps(root / "b", {"forge": "Autre chose."})
            with self.assertRaises(CapabilityError):
                load_dictionary(["a=" + str(root / "a"), "b=" + str(root / "b")])

    def test_absent_donne_dictionnaire_vide(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(load_dictionary(tmp), {})

    def test_racines_depuis_les_modules(self):
        # Le dictionnaire vit à la racine de la source : <source>/modules
        # pour les modules, <source>/capabilities.yaml pour le dictionnaire.
        sources = [("generique", Path("/x/modules")), ("entreprise", Path("/y/modules"))]
        roots = dictionary_sources(sources)
        self.assertEqual(
            roots, [("generique", Path("/x")), ("entreprise", Path("/y"))])


class DeclarationTest(unittest.TestCase):
    """Clés `capabilities` et `depends.capabilities`."""

    def test_fourniture(self):
        self.assertEqual(parse_capabilities({"capabilities": ["forge"]}, "module m"),
                         ["forge"])

    def test_fourniture_vide(self):
        self.assertEqual(parse_capabilities({}, "module m"), [])

    def test_fourniture_forme_invalide(self):
        with self.assertRaises(CapabilityError):
            parse_capabilities({"capabilities": "forge"}, "module m")

    def test_demande(self):
        meta = {"depends": {"modules": ["x"], "capabilities": ["mailer"]}}
        self.assertEqual(parse_depends_capabilities(meta, "skill s"), ["mailer"])

    def test_demande_sans_depends(self):
        self.assertEqual(parse_depends_capabilities({}, "skill s"), [])

    def test_depends_accepte_la_cle_capabilities(self):
        # parse_depends ne doit pas refuser la clé : elle est consommée
        # par parse_depends_capabilities (rétrocompatibilité des autres clés).
        from deps.graph import parse_depends

        meta = {"depends": {"modules": ["x"], "capabilities": ["mailer"]}}
        deps = parse_depends(meta, "rule", "règle r")
        self.assertEqual(deps["modules"], ["x"])

    def test_hors_dictionnaire_refuse(self):
        with self.assertRaises(CapabilityError) as ctx:
            check_declared({"forge": ""}, ["forge", "mailler"], "module m")
        self.assertIn("mailler", str(ctx.exception))

    def test_dans_dictionnaire_accepte(self):
        check_declared({"forge": "", "mailer": ""}, ["forge"], "module m")


class FournisseursTest(unittest.TestCase):
    """Index fournisseurs et compétences couvertes."""

    class Item:
        def __init__(self, caps):
            self.capabilities = caps

    def test_providers_map(self):
        items = {"gitlab": self.Item(["forge"]), "thunderbird": self.Item(["mailer", "agenda"])}
        self.assertEqual(
            providers_map(items),
            {"forge": {"gitlab"}, "mailer": {"thunderbird"}, "agenda": {"thunderbird"}})

    def test_covered(self):
        items = {"gitlab": self.Item(["forge"]), "github": self.Item(["forge"])}
        self.assertEqual(covered(items, {"gitlab"}), {"forge"})
        self.assertEqual(covered(items, set()), set())

    def test_fmt_capability(self):
        self.assertEqual(fmt_capability("forge"), "compétence forge")
        self.assertEqual(
            fmt_capability("forge", {"github", "gitlab"}),
            "compétence forge (fournisseurs : github, gitlab)")
        self.assertEqual(
            fmt_capability("forge", set()),
            "compétence forge (aucun fournisseur au catalogue)")


class SatisfactionTest(unittest.TestCase):
    """« en attente » : une compétence non couverte retient l'asset."""

    class Item:
        def __init__(self, caps):
            self.depends_capabilities = caps

    def graph(self, needs):
        return DepGraph({}, capability_needs={("skill", "s"): needs})

    def test_couverte(self):
        ok, pending = resolvable(self.graph(["forge"]), "skill", {"s"},
                                 {COVERED_KEY: {"forge"}})
        self.assertEqual(ok, {("skill", "s")})
        self.assertEqual(pending, {})

    def test_non_couverte_en_attente(self):
        ok, pending = resolvable(self.graph(["forge"]), "skill", {"s"},
                                 {COVERED_KEY: set()})
        self.assertEqual(ok, set())
        self.assertEqual(pending, {("skill", "s"): ["compétence forge"]})

    def test_absence_de_pseudo_famille_ne_casse_rien(self):
        # Sans clé COVERED_KEY (actives « nues », appels historiques),
        # une demande de compétence reste non satisfaite — jamais oubliée.
        ok, pending = resolvable(self.graph(["forge"]), "skill", {"s"}, {})
        self.assertEqual(ok, set())
        self.assertEqual(pending, {("skill", "s"): ["compétence forge"]})


if __name__ == "__main__":
    unittest.main()
