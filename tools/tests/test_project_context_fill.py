#!/usr/bin/env python3
"""Tests du renseignement du contexte projet à l'activation (fill).

Pourquoi ces tests : la fonction protège le contrat « demander les
données requises par un asset, jamais bloquer » — ils vérifient que les
chemins sont pris dans la fermeture transitive de l'activation, que le
repli non interactif ne fait qu'avertir (une automatisation ne doit
jamais attendre une saisie), et que rien n'est écrit sans réponse
explicite de l'utilisateur.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_project_context_fill.py
"""

import argparse
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from assets import cli as asset_cli  # noqa: E402
from deps.apply import load_snapshot  # noqa: E402
from project_context import fill as fill_mod  # noqa: E402
from project_context.yaml import load_yaml_file  # noqa: E402
from tests.test_assets_cli import make_skill  # noqa: E402
from tests.test_context_config import make_context_fragment  # noqa: E402

BASE_SCHEMA = {
    "properties": {
        "urls": {
            "properties": {
                "local": {"type": "string",
                          "description": "URL de l'environnement local."},
                "staging": {"type": ["string", "null"]},
            }
        },
        "people": {"type": ["array", "null"]},
    },
    "x-required": ["urls.local"],
    "x-recommended": ["urls.staging", "people"],
}

CONTEXT_YAML = """\
# Contexte de test — commentaires conservés.
urls:
  local: ""
  staging: ""
people:
"""


class FakeAsk:
    """Joue des réponses puis None (= fin d'interaction)."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.questions = []

    def __call__(self, question):
        self.questions.append(question)
        return self.answers.pop(0) if self.answers else None


class FillTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.config_dir = root / "config"
        self.config_dir.mkdir()
        self.context_file = self.config_dir / "project-context.yaml"
        self.context_file.write_text(CONTEXT_YAML)
        for family in ("modules", "rules", "skills", "contexts"):
            (root / family).mkdir()
        make_context_fragment(root / "contexts", "base", BASE_SCHEMA,
                              default=True)
        make_skill(root / "skills", "outil", default=False, contexts=("base",))
        self.root = root

    def tearDown(self):
        self._tmp.cleanup()

    def snap(self):
        return load_snapshot(str(self.config_dir), self.root / "modules",
                             self.root / "skills", self.root / "rules",
                             self.root / "contexts")

    def fill(self, answers=(), interactive=True):
        ask = FakeAsk(answers)
        with mock.patch.object(fill_mod, "ask", ask):
            summary = fill_mod.fill_after_enable(
                self.snap(), {"requests": {("skill", "outil")}},
                interactive=interactive)
        return summary, ask

    # ------------------------------------------------------- collecte

    def test_chemins_apportes_transitivement(self):
        snap = self.snap()
        nodes = snap.graph.closure_down({("skill", "outil")})
        required, recommended = fill_mod.brought_paths(snap, nodes)
        self.assertEqual([e.path for e in required], ["urls.local"])
        self.assertEqual([e.path for e in recommended],
                         ["urls.staging", "people"])
        self.assertEqual(required[0].origins, ["base"])
        self.assertIn("environnement local", required[0].description)
        self.assertTrue(required[0].scalar)
        self.assertFalse(recommended[1].scalar)  # liste : pas de saisie ligne

    # --------------------------------------------------- non interactif

    def test_repli_non_interactif_liste_sans_ecrire(self):
        summary, ask = self.fill(interactive=False)
        self.assertEqual(ask.questions, [])
        self.assertEqual(summary["missing"], ["urls.local", "urls.staging"])
        self.assertEqual(summary["manual"], ["people"])
        self.assertEqual(summary["filled"], [])
        self.assertEqual(self.context_file.read_text(), CONTEXT_YAML)
        text = "\n".join(summary["lines"])
        self.assertIn("données requises manquantes", text)
        self.assertIn("urls.local", text)

    def test_non_scalaire_jamais_demande(self):
        summary, ask = self.fill(answers=["http://localhost", "https://s"])
        # « people » (liste) : pas de prompt, à compléter manuellement.
        self.assertEqual(len(ask.questions), 2)
        self.assertEqual(summary["manual"], ["people"])
        self.assertIn("manuellement", "\n".join(summary["lines"]))

    # ------------------------------------------------------ interactif

    def test_saisie_ecrit_et_preserve_le_commentaire(self):
        summary, _ = self.fill(answers=["http://localhost:8080", ""])
        self.assertEqual(summary["filled"], ["urls.local"])
        self.assertEqual(summary["skipped"], ["urls.staging"])
        text = self.context_file.read_text()
        self.assertIn('  local: "http://localhost:8080"', text)
        self.assertIn("# Contexte de test", text)
        self.assertEqual(load_yaml_file(self.context_file)["urls"]["staging"], "")

    def test_requis_saute_est_signale(self):
        summary, _ = self.fill(answers=["", ""])
        self.assertEqual(summary["skipped"], ["urls.local", "urls.staging"])
        self.assertIn("requis laissé vide", "\n".join(summary["lines"]))

    def test_reponse_vide_ne_modifie_pas_le_fichier(self):
        self.fill(answers=["", ""])
        self.assertEqual(self.context_file.read_text(), CONTEXT_YAML)

    def test_deja_present_ne_rappelle_rien(self):
        self.context_file.write_text(
            'urls:\n  local: "http://localhost"\n  staging: "https://s"\n'
            'people:\n  - name: "X"\n')
        summary, ask = self.fill(answers=[])
        self.assertEqual(ask.questions, [])
        self.assertEqual(summary["lines"], [])

    def test_eof_bascule_sans_bloquer(self):
        summary, ask = self.fill(answers=[None])
        # Une seule tentative, puis repli non interactif.
        self.assertEqual(len(ask.questions), 1)
        self.assertEqual(summary["missing"], ["urls.local", "urls.staging"])
        self.assertEqual(summary["manual"], ["people"])

    # ------------------------------------------------ intégration CLI

    def test_asset_enable_declenche_le_remplissage(self):
        make_skill(self.root / "skills", "outil2", default=False,
                   contexts=("base",))
        ask = FakeAsk([])  # jamais de saisie réelle dans un test
        with mock.patch.object(fill_mod, "ask", ask):
            payload = asset_cli.cmd_enable(
                argparse.Namespace(config_dir=str(self.config_dir), json=False,
                                   cascade=False, names=["outil2"], type="all"),
                self.snap())
        self.assertEqual(payload["context_fill"]["missing"],
                         ["urls.local", "urls.staging"])
        self.assertEqual(payload["context_fill"]["manual"], ["people"])
        self.assertIn("AVERTISSEMENT contexte projet",
                      "\n".join(payload["lines"]))


if __name__ == "__main__":
    unittest.main()
