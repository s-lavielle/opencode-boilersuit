#!/usr/bin/env python3
"""Tests unaires de la résolution de configuration (couches, fusion).

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_config_resolve.py
"""

import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config_resolve import (  # noqa: E402
    MergeError,
    explain_lines,
    load_surcharge,
    merge,
    render,
    resolve,
    resolve_and_write,
)
from config_resolve.merge import APPEND  # noqa: E402
from module_config.jsonc import jsonc_to_json  # noqa: E402
from module_config.model import generated_config  # noqa: E402


class MergeTest(unittest.TestCase):
    """Sémantique de fusion : ajout, surcharge, remplacement, $append."""

    def test_ajout_cle_absente(self):
        result = merge({}, {"model": "m/one"}, "surcharge")
        self.assertEqual(result, {"model": "m/one"})

    def test_surcharge_scalaire(self):
        result = merge({"model": "m/base"}, {"model": "m/surcharge"}, "surcharge")
        self.assertEqual(result["model"], "m/surcharge")

    def test_fusion_profonde_partielle(self):
        base = {"mcp": {"servers": {"gitlab": {"command": ["a"], "timeout": 1}}}}
        layer = {"mcp": {"servers": {"gitlab": {"timeout": 2}}}}
        result = merge(base, layer, "surcharge")
        # Seule l'option visée est écrasée ; le reste du serveur est préservé.
        self.assertEqual(result["mcp"]["servers"]["gitlab"],
                         {"command": ["a"], "timeout": 2})

    def test_tableau_remplace_par_defaut(self):
        base = {"permissions": [{"effect": "allow"}]}
        layer = {"permissions": [{"effect": "ask"}]}
        result = merge(base, layer, "surcharge")
        self.assertEqual(result["permissions"], [{"effect": "ask"}])

    def test_append_sur_base_absente(self):
        result = merge({}, {"instructions": {APPEND: ["a.md"]}}, "surcharge")
        self.assertEqual(result["instructions"], ["a.md"])

    def test_append_sur_base_liste(self):
        base = {"instructions": ["base.md"]}
        layer = {"instructions": {APPEND: ["extra.md"]}}
        result = merge(base, layer, "surcharge")
        self.assertEqual(result["instructions"], ["base.md", "extra.md"])

    def test_append_dedoublonne(self):
        base = {"plugins": ["./p1"]}
        layer = {"plugins": {APPEND: ["./p1", "./p2", "./p2"]}}
        result = merge(base, layer, "surcharge")
        self.assertEqual(result["plugins"], ["./p1", "./p2"])

    def test_append_sur_base_non_liste(self):
        base = {"model": "m/one"}
        layer = {"model": {APPEND: ["x"]}}
        with self.assertRaises(MergeError):
            merge(base, layer, "surcharge")

    def test_append_valeur_non_liste(self):
        with self.assertRaises(MergeError):
            merge({}, {"instructions": {APPEND: "a.md"}}, "surcharge")

    def test_operateur_mal_forme(self):
        # Un objet opérateur porte un seul opérateur et rien d'autre.
        layer = {"instructions": {APPEND: ["a.md"], "autre": 1}}
        with self.assertRaises(MergeError):
            merge({}, layer, "surcharge")

    def test_operateur_inconnu(self):
        with self.assertRaises(MergeError) as ctx:
            merge({}, {"x": {"$bidule": 1}}, "surcharge")
        self.assertIn("$bidule", str(ctx.exception))

    def test_remove_reserve_non_implemente(self):
        # `$remove` est prévu (suppression d'un réglage de base) : son
        # usage doit le dire, jamais être silencieux ni laisser passer.
        with self.assertRaises(MergeError) as ctx:
            merge({"model": "m/one"}, {"$remove": ["model"]}, "surcharge")
        self.assertIn("pas encore implémenté", str(ctx.exception))

    def test_cle_operateur_inconnue(self):
        # Une clé $… de couche (hors $schema) est un opérateur : refusée.
        with self.assertRaises(MergeError):
            merge({}, {"$bidule": ["x"]}, "surcharge")

    def test_schema_nest_pas_un_operateur(self):
        # `$schema` est une clé de config scalaire, pas un opérateur.
        base = {"$schema": "https://opencode.ai/config.json"}
        layer = {"$schema": "https://opencode.ai/config.json", "model": "m/one"}
        result = merge(base, layer, "surcharge")
        self.assertEqual(result["$schema"], "https://opencode.ai/config.json")

    def test_entrees_non_modifiees(self):
        base = {"mcp": {"servers": {"a": {"x": 1}}}}
        layer = {"mcp": {"servers": {"a": {"x": 2}}}}
        base_copy, layer_copy = copy.deepcopy(base), copy.deepcopy(layer)
        merge(base, layer, "surcharge")
        self.assertEqual(base, base_copy)
        self.assertEqual(layer, layer_copy)

    def test_trace_base_et_source(self):
        base = {"model": "m/base", "shell": "/bin/sh"}
        layer = {"model": "m/one"}
        trace: dict = {}
        merge(base, layer, "surcharge", trace)
        self.assertEqual(trace, {"model": "surcharge", "shell": "base"})

    def test_trace_append_combine(self):
        trace: dict = {}
        merge({"instructions": ["a.md"]}, {"instructions": {APPEND: ["b.md"]}},
              "surcharge", trace)
        self.assertEqual(trace["instructions"], "base + surcharge")

    def test_trace_remplacement_oublie_le_sous_arbre(self):
        # Un sous-arbre remplacé ne laisse pas d'étiquettes périmées.
        base = {"mcp": {"servers": {"a": {"command": ["x"]}}}}
        trace: dict = {}
        result = merge(base, {"mcp": ["remplacé"]}, "surcharge", trace)
        self.assertEqual(result["mcp"], ["remplacé"])
        self.assertEqual(trace, {"mcp": "surcharge"})


class ResolveTest(unittest.TestCase):
    """Ordre des couches, artefact rendu, diagnostic de provenance."""

    BASE = {"$schema": "https://opencode.ai/config.json", "model": "m/base"}
    GENERATED = {"mcp": {"servers": {"gitlab": {"command": ["g"]}}}}
    SURCHARGE = {"model": "m/one", "mcp": {"servers": {"gitlab": {"timeout": 9}}}}

    def test_ordre_des_couches(self):
        config, trace = resolve(self.BASE, self.GENERATED, self.SURCHARGE)
        self.assertEqual(config["model"], "m/one")
        self.assertEqual(config["mcp"]["servers"]["gitlab"],
                         {"command": ["g"], "timeout": 9})
        self.assertEqual(trace["model"], "surcharge")
        self.assertEqual(trace["mcp.servers.gitlab.command"], "modules")
        self.assertEqual(trace["mcp.servers.gitlab.timeout"], "surcharge")
        self.assertEqual(trace["$schema"], "base")

    def test_surcharge_absente(self):
        config, trace = resolve(self.BASE, self.GENERATED, {})
        self.assertEqual(config["model"], "m/base")
        self.assertEqual(trace["model"], "base")

    def test_render_entete_et_jsonc_valide(self):
        config, _ = resolve(self.BASE, self.GENERATED, self.SURCHARGE)
        text = render(config)
        self.assertIn("NE PAS ÉDITER", text)
        self.assertTrue(text.startswith("//"))
        parsed = json.loads(jsonc_to_json(text))
        self.assertEqual(parsed["model"], "m/one")

    def test_resolve_and_write_ecrit_artefact(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            (config_dir / "opencode.surcharge.jsonc").write_text(
                '{\n  // la surcharge parle\n  "model": "m/one",\n'
                '  "mcp": {"servers": {"gitlab": {"timeout": 9}}}\n}\n',
                encoding="utf-8")
            resolve_and_write(config_dir, self.BASE, self.GENERATED)
            artifact = config_dir / "opencode.jsonc"
            self.assertTrue(artifact.is_file())
            parsed = json.loads(jsonc_to_json(artifact.read_text()))
            self.assertEqual(parsed["model"], "m/one")
            self.assertEqual(parsed["mcp"]["servers"]["gitlab"]["timeout"], 9)

    def test_surcharge_non_objet_refusee(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            (config_dir / "opencode.surcharge.jsonc").write_text("[1]",
                                                                 encoding="utf-8")
            with self.assertRaises(Exception):
                load_surcharge(config_dir)

    def test_explain_lines(self):
        config, trace = resolve(self.BASE, self.GENERATED, self.SURCHARGE)
        lines = explain_lines(trace, config)
        text = "\n".join(lines)
        self.assertIn("model", text)
        self.assertIn("surcharge", text)
        self.assertIn("base", text)
        self.assertIn("modules", text)


class GeneratedConfigTest(unittest.TestCase):
    """Couche « modules » calculée en mémoire (model.generated_config)."""

    class Stub:
        def __init__(self, name, servers, rules, plugins):
            self.name = name
            self.servers = servers
            self.rules = rules
            self.plugins = plugins

    def test_couche_modules(self):
        modules = {
            "t/alpha": self.Stub("t/alpha", {"srv": {"type": "local"}},
                                ["rules/usage.md"], ["plugin"]),
        }
        layer = generated_config(modules, ["t/alpha", "t/inconnu"])
        self.assertEqual(layer["mcp"]["servers"], {"srv": {"type": "local"}})
        self.assertIn("./modules/t/alpha/plugin", layer["plugins"][APPEND])
        self.assertIn("~/.config/opencode/modules/t/alpha/rules/usage.md",
                      layer["instructions"][APPEND])
        # Les tableaux de la couche complète la base ($append) :
        # jamais un remplacement qui effacerait les entrées de base.
        self.assertIn(APPEND, layer["plugins"])
        self.assertIn(APPEND, layer["instructions"])


if __name__ == "__main__":
    unittest.main()
