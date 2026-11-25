#!/usr/bin/env python3
"""Tests unaires du système de dépendances (tools/deps/).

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
    return {"modules": [], "skills": [], "rules": [], "settings": []}


def with_deps(**kw):
    d = empty()
    d.update(kw)
    return d


class ParseDependsTest(unittest.TestCase):
    """Vocabulaire unifié et formes historiques."""

    def test_unifie(self):
        deps = parse_depends({"depends": {"modules": ["m"], "skills": ["s"]}},
                             "rule", "règle x")
        self.assertEqual(deps["modules"], ["m"])
        self.assertEqual(deps["skills"], ["s"])
        self.assertEqual(deps["rules"], [])

    def test_vide(self):
        self.assertEqual(parse_depends({}, "rule", "règle x"), empty())

    def test_forme_historique_module_liste(self):
        self.assertEqual(parse_depends({"depends": ["a", "b"]}, "module", "module x"),
                         with_deps(modules=["a", "b"]))

    def test_forme_historique_skill_requires_modules(self):
        deps = parse_depends({"requires": {"modules": ["gitlab"]}}, "skill", "skill x")
        self.assertEqual(deps["modules"], ["gitlab"])

    def test_dependance_vers_le_haut_refusee(self):
        with self.assertRaises(DepError):
            parse_depends({"depends": {"rules": ["r"]}}, "skill", "skill x")
        with self.assertRaises(DepError):
            parse_depends({"depends": {"skills": ["s"]}}, "module", "module x")

    def test_cle_inconnue(self):
        with self.assertRaises(DepError):
            parse_depends({"depends": {"trucs": ["t"]}}, "rule", "règle x")

    def test_fmt_et_fmt_depends(self):
        self.assertEqual(fmt(("skill", "x")), "skill x")
        self.assertEqual(fmt_depends(with_deps(modules=["gitlab"], skills=["s"])),
                         ["module gitlab", "skill s"])


class GraphTest(unittest.TestCase):
    def setUp(self):
        self.graph = DepGraph({
            ("module", "m"): empty(),
            ("skill", "s1"): with_deps(modules=["m"]),
            ("skill", "s2"): with_deps(skills=["s1"]),
            ("rule", "r1"): with_deps(skills=["s2"], modules=["m"]),
            ("rule", "r2"): with_deps(rules=["r1"]),
            ("rule", "r3"): with_deps(rules=["r4"]),   # cible inconnue
        })

    def test_deps_et_inconnues(self):
        self.assertEqual(self.graph.deps(("rule", "r1")),
                         {("skill", "s2"), ("module", "m")})
        self.assertEqual(self.graph.unknown(("rule", "r3")), [("rule", "r4")])

    def test_fermeture_descendante(self):
        self.assertEqual(self.graph.closure_down({("rule", "r2")}),
                         {("rule", "r2"), ("rule", "r1"), ("skill", "s2"),
                          ("skill", "s1"), ("module", "m")})

    def test_fermeture_montante(self):
        self.assertEqual(self.graph.closure_up({("module", "m")}),
                         {("module", "m"), ("skill", "s1"), ("skill", "s2"),
                          ("rule", "r1"), ("rule", "r2")})

    def test_sans_cycle(self):
        self.graph.check_cycles()  # r3 -> r4 inconnue : pas un cycle

    def test_cycle_detecte(self):
        graph = DepGraph({
            ("skill", "a"): with_deps(skills=["b"]),
            ("skill", "b"): with_deps(skills=["a"]),
        })
        with self.assertRaises(DepError) as ctx:
            graph.check_cycles()
        self.assertIn("cycle de dépendances", str(ctx.exception))

    def test_topo_dependances_d_abord(self):
        nodes = {("rule", "r2"), ("rule", "r1"), ("skill", "s2"),
                 ("skill", "s1"), ("module", "m")}
        order = self.graph.topo(nodes)
        self.assertLess(order.index(("module", "m")), order.index(("skill", "s1")))
        self.assertLess(order.index(("skill", "s1")), order.index(("skill", "s2")))
        self.assertLess(order.index(("skill", "s2")), order.index(("rule", "r1")))
        self.assertLess(order.index(("rule", "r1")), order.index(("rule", "r2")))


class PlanTest(unittest.TestCase):
    def setUp(self):
        self.graph = DepGraph({
            ("module", "m"): empty(),
            ("skill", "s1"): with_deps(modules=["m"]),
            ("rule", "r1"): with_deps(skills=["s1"]),
        })

    def test_enable_sans_cascade_refus(self):
        with self.assertRaises(DepError) as ctx:
            plan_enable(self.graph,
                        {"module": set(), "skill": set(), "rule": set()},
                        {"module": set(), "skill": set(), "rule": set()},
                        {("rule", "r1")}, cascade=False)
        msg = str(ctx.exception)
        self.assertIn("règle r1 nécessite skill s1", msg)
        self.assertIn("asset enable --type skill <projet> s1", msg)
        self.assertIn("--cascade r1", msg)

    def test_enable_sans_cascade_coactivation(self):
        # Co-activer toute la chaîne ne demande pas de cascade.
        new_wanted, pulled = plan_enable(
            self.graph,
            {"module": set(), "skill": set(), "rule": set()},
            {"module": set(), "skill": set(), "rule": set()},
            {("rule", "r1"), ("skill", "s1"), ("module", "m")}, cascade=False)
        self.assertEqual(new_wanted["rule"], {"r1"})
        self.assertEqual(new_wanted["skill"], {"s1"})
        self.assertEqual(new_wanted["module"], {"m"})
        self.assertEqual(pulled, set())

    def test_enable_cascade_tire_la_fermeture(self):
        new_wanted, pulled = plan_enable(
            self.graph,
            {"module": set(), "skill": set(), "rule": set()},
            {"module": set(), "skill": set(), "rule": set()},
            {("rule", "r1")}, cascade=True)
        self.assertEqual(new_wanted,
                         {"module": {"m"}, "skill": {"s1"}, "rule": {"r1"},
                          "settings": set()})
        self.assertEqual(pulled, {("module", "m"), ("skill", "s1")})

    def test_enable_dependance_deja_active_non_tiree(self):
        new_wanted, pulled = plan_enable(
            self.graph,
            {"module": {"m"}, "skill": set(), "rule": set()},
            {"module": {"m"}, "skill": set(), "rule": set()},
            {("rule", "r1")}, cascade=True)
        self.assertEqual(pulled, {("skill", "s1")})
        self.assertEqual(new_wanted["module"], {"m"})

    def test_disable_sans_cascade_refus(self):
        with self.assertRaises(DepError) as ctx:
            plan_disable(self.graph,
                         {"module": {"m"}, "skill": {"s1"}, "rule": {"r1"}},
                         {"module": {"m"}, "skill": {"s1"}, "rule": {"r1"}},
                         {("skill", "s1")}, cascade=False)
        self.assertIn("encore requis par règle r1", str(ctx.exception))

    def test_disable_cascade_retire_les_dependants(self):
        new_wanted, removed = plan_disable(
            self.graph,
            {"module": {"m"}, "skill": {"s1"}, "rule": {"r1"}},
            {"module": {"m"}, "skill": {"s1"}, "rule": {"r1"}},
            {("skill", "s1")}, cascade=True)
        self.assertEqual(new_wanted["skill"], set())
        self.assertEqual(new_wanted["rule"], set())
        self.assertEqual(new_wanted["module"], {"m"})
        self.assertEqual(removed, {("rule", "r1")})


class ResolvableTest(unittest.TestCase):
    def test_point_fixe_intra_couche(self):
        graph = DepGraph({
            ("skill", "base"): empty(),
            ("skill", "a"): with_deps(skills=["base"]),
            ("skill", "b"): with_deps(skills=["a"]),
        })
        ok, pending = resolvable(graph, "skill", {"a", "b"}, {"module": set()})
        self.assertEqual(ok, set())
        self.assertEqual(pending[("skill", "a")], ["skill base"])
        self.assertEqual(pending[("skill", "b")], ["skill a"])

        ok, pending = resolvable(graph, "skill", {"a", "b", "base"},
                                 {"module": set()})
        self.assertEqual(ok, {("skill", "base"), ("skill", "a"), ("skill", "b")})
        self.assertEqual(pending, {})

    def test_hors_catalogue_actif_satisfait(self):
        # Dépendance hors catalogue (skill ou module perso) : satisfaite
        # si elle figure parmi les actifs.
        graph = DepGraph({("rule", "r"): with_deps(skills=["perso"])})
        ok, pending = resolvable(graph, "rule", {"r"}, {"skill": {"perso"}})
        self.assertEqual(ok, {("rule", "r")})
        ok, pending = resolvable(graph, "rule", {"r"}, {"skill": set()})
        self.assertEqual(pending[("rule", "r")], ["skill perso"])


if __name__ == "__main__":
    unittest.main()
