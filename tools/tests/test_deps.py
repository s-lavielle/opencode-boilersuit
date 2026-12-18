#!/usr/bin/env python3
"""Tests unaires du système de dépendances (tools/deps/).

Le socle ne porte que la famille **module** : les dépendances vers les
familles de l'outillage complémentaire (skills, rules, settings) sont
tolérées mais jamais évaluées. Les algorithmes du graphe (cycles,
fermetures, tri topologique, point fixe) sont agnostiques du type : ils
sont exercés ici sur des chaînes module → module.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from deps.graph import (  # noqa: E402
    DepError,
    DepGraph,
    fmt,
    fmt_depends,
    parse_depends,
)
from deps.plan import plan_disable, plan_enable, resolvable  # noqa: E402


def empty():
    return {"modules": []}


def with_deps(**kw):
    d = empty()
    d.update(kw)
    return d


class ParseDependsTest(unittest.TestCase):
    """Vocabulaire unifié, formes historiques et clés douces."""

    def test_unifie(self):
        deps = parse_depends({"depends": {"modules": ["m"]}},
                             "module", "module x")
        self.assertEqual(deps, {"modules": ["m"]})

    def test_vide(self):
        self.assertEqual(parse_depends({}, "module", "module x"), empty())

    def test_forme_historique_module_liste(self):
        self.assertEqual(parse_depends({"depends": ["a", "b"]}, "module", "module x"),
                         with_deps(modules=["a", "b"]))

    def test_forme_historique_requires_modules(self):
        deps = parse_depends({"requires": {"modules": ["zereight/mcp-gitlab"]}},
                             "module", "module x")
        self.assertEqual(deps["modules"], ["zereight/mcp-gitlab"])

    def test_familles_complementaires_ignorees(self):
        # depends.settings / skills / rules : tolérées (outillage
        # complémentaire), jamais évaluées dans le socle.
        deps = parse_depends(
            {"depends": {"modules": ["m"], "settings": ["git-base"],
                         "skills": ["s"], "rules": ["r"]}},
            "module", "module x")
        self.assertEqual(deps, {"modules": ["m"]})

    def test_cle_inconnue(self):
        with self.assertRaises(DepError):
            parse_depends({"depends": {"trucs": ["t"]}}, "module", "module x")

    def test_hors_couche_refuse(self):
        # Seul le type `module` existe ici : un autre type n'a pas de
        # vocabulaire de dépendances.
        with self.assertRaises(DepError):
            parse_depends({"depends": {"modules": ["m"]}}, "autre", "autre x")

    def test_fmt_et_fmt_depends(self):
        self.assertEqual(fmt(("module", "x")), "module x")
        self.assertEqual(fmt_depends(with_deps(modules=["gitlab", "zereight/mcp-gitlab"])),
                         ["module gitlab", "module zereight/mcp-gitlab"])


class GraphTest(unittest.TestCase):
    def setUp(self):
        self.graph = DepGraph({
            ("module", "m"): empty(),
            ("module", "s1"): with_deps(modules=["m"]),
            ("module", "s2"): with_deps(modules=["s1"]),
            ("module", "r1"): with_deps(modules=["s2", "m"]),
            ("module", "r2"): with_deps(modules=["r1"]),
            ("module", "r3"): with_deps(modules=["r4"]),   # cible inconnue
        })

    def test_deps_et_inconnues(self):
        self.assertEqual(self.graph.deps(("module", "r1")),
                         {("module", "s2"), ("module", "m")})
        self.assertEqual(self.graph.unknown(("module", "r3")), [("module", "r4")])

    def test_fermeture_descendante(self):
        self.assertEqual(self.graph.closure_down({("module", "r2")}),
                         {("module", "r2"), ("module", "r1"), ("module", "s2"),
                          ("module", "s1"), ("module", "m")})

    def test_fermeture_montante(self):
        self.assertEqual(self.graph.closure_up({("module", "m")}),
                         {("module", "m"), ("module", "s1"), ("module", "s2"),
                          ("module", "r1"), ("module", "r2")})

    def test_sans_cycle(self):
        self.graph.check_cycles()  # r3 -> r4 inconnue : pas un cycle

    def test_cycle_detecte(self):
        graph = DepGraph({
            ("module", "a"): with_deps(modules=["b"]),
            ("module", "b"): with_deps(modules=["a"]),
        })
        with self.assertRaises(DepError) as ctx:
            graph.check_cycles()
        self.assertIn("cycle de dépendances", str(ctx.exception))

    def test_topo_dependances_d_abord(self):
        nodes = {("module", "r2"), ("module", "r1"), ("module", "s2"),
                 ("module", "s1"), ("module", "m")}
        order = self.graph.topo(nodes)
        self.assertLess(order.index(("module", "m")), order.index(("module", "s1")))
        self.assertLess(order.index(("module", "s1")), order.index(("module", "s2")))
        self.assertLess(order.index(("module", "s2")), order.index(("module", "r1")))
        self.assertLess(order.index(("module", "r1")), order.index(("module", "r2")))


class PlanTest(unittest.TestCase):
    def setUp(self):
        self.graph = DepGraph({
            ("module", "m"): empty(),
            ("module", "s1"): with_deps(modules=["m"]),
            ("module", "r1"): with_deps(modules=["s1"]),
        })

    def test_enable_sans_cascade_refus(self):
        with self.assertRaises(DepError) as ctx:
            plan_enable(self.graph,
                        {"module": set()},
                        {"module": set()},
                        {("module", "r1")}, cascade=False)
        msg = str(ctx.exception)
        self.assertIn("module r1 nécessite module s1", msg)
        self.assertIn("asset enable --type module <projet> s1", msg)
        self.assertIn("--cascade r1", msg)

    def test_enable_sans_cascade_coactivation(self):
        # Co-activer toute la chaîne ne demande pas de cascade.
        new_wanted, pulled = plan_enable(
            self.graph,
            {"module": set()},
            {"module": set()},
            {("module", "r1"), ("module", "s1"), ("module", "m")}, cascade=False)
        self.assertEqual(new_wanted["module"], {"r1", "s1", "m"})
        self.assertEqual(pulled, set())

    def test_enable_cascade_tire_la_fermeture(self):
        new_wanted, pulled = plan_enable(
            self.graph,
            {"module": set()},
            {"module": set()},
            {("module", "r1")}, cascade=True)
        self.assertEqual(new_wanted, {"module": {"m", "s1", "r1"}})
        self.assertEqual(pulled, {("module", "m"), ("module", "s1")})

    def test_enable_dependance_deja_active_non_tiree(self):
        new_wanted, pulled = plan_enable(
            self.graph,
            {"module": {"m"}},
            {"module": {"m"}},
            {("module", "r1")}, cascade=True)
        self.assertEqual(pulled, {("module", "s1")})
        self.assertEqual(new_wanted["module"], {"m", "s1", "r1"})

    def test_disable_sans_cascade_refus(self):
        with self.assertRaises(DepError) as ctx:
            plan_disable(self.graph,
                         {"module": {"m", "s1", "r1"}},
                         {"module": {"m", "s1", "r1"}},
                         {("module", "s1")}, cascade=False)
        self.assertIn("encore requis par module r1", str(ctx.exception))

    def test_disable_cascade_retire_les_dependants(self):
        new_wanted, removed = plan_disable(
            self.graph,
            {"module": {"m", "s1", "r1"}},
            {"module": {"m", "s1", "r1"}},
            {("module", "s1")}, cascade=True)
        self.assertEqual(new_wanted["module"], {"m"})
        self.assertEqual(removed, {("module", "r1")})


class ResolvableTest(unittest.TestCase):
    def test_point_fixe_intra_couche(self):
        graph = DepGraph({
            ("module", "base"): empty(),
            ("module", "a"): with_deps(modules=["base"]),
            ("module", "b"): with_deps(modules=["a"]),
        })
        ok, pending = resolvable(graph, "module", {"a", "b"}, {"module": set()})
        self.assertEqual(ok, set())
        self.assertEqual(pending[("module", "a")], ["module base"])
        self.assertEqual(pending[("module", "b")], ["module a"])

        ok, pending = resolvable(graph, "module", {"a", "b", "base"},
                                 {"module": set()})
        self.assertEqual(ok, {("module", "base"), ("module", "a"), ("module", "b")})
        self.assertEqual(pending, {})

    def test_hors_catalogue_actif_satisfait(self):
        # Dépendance hors catalogue (module perso d'un projet) : satisfaite
        # si elle figure parmi les actifs.
        graph = DepGraph({("module", "r"): with_deps(modules=["perso"])})
        ok, pending = resolvable(graph, "module", {"r"}, {"module": {"perso"}})
        self.assertEqual(ok, {("module", "r")})
        ok, pending = resolvable(graph, "module", {"r"}, {"module": set()})
        self.assertEqual(pending[("module", "r")], ["module perso"])


if __name__ == "__main__":
    unittest.main()
