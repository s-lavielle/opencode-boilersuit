#!/usr/bin/env python3
"""Tests du renseignement du contexte projet à l'activation (fill).

Pourquoi ces tests : la fonctionnalité protège le contrat « demander les
données requises par un asset, **obligatoirement** » — ils vérifient que
les chemins sont pris dans la fermeture transitive de l'activation, que
sans interaction un requis manquant **refuse l'activation avant toute
modification d'état** (décision 2026-11-22 : un repli silencieux laissait
activer en contexte incomplet), et que rien n'est écrit sans réponse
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
from project_context.edit import retire  # noqa: E402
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
        "people": {
            "type": ["array", "null"],
            "items": {"properties": {
                "name": {"type": "string"},
                "gitlab_username": {"type": ["string", "null"]},
            }},
        },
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
            summary = fill_mod.fill_for_enable(
                self.snap(), {("skill", "outil")}, interactive=interactive)
        return summary, ask

    def enable(self, name, *, tty, answers=(), action="enable"):
        """cmd_enable/disable avec TTY simulé et saisie jouée (jamais
        d'entrée réelle dans un test)."""
        ask = FakeAsk(answers)
        with mock.patch("common.prompt.interactive", return_value=tty), \
                mock.patch.object(fill_mod, "ask", ask):
            command = (asset_cli.cmd_enable if action == "enable"
                       else asset_cli.cmd_disable)
            return command(
                argparse.Namespace(config_dir=str(self.config_dir), json=False,
                                   cascade=False, names=[name], type="all"),
                self.snap())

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

    # ------------------------------------------------- sans interaction

    def test_sans_interaction_requis_manquants_bloquent(self):
        summary, ask = self.fill(interactive=False)
        self.assertEqual(ask.questions, [])
        self.assertEqual(summary["missing"], ["urls.local", "urls.staging"])
        self.assertEqual(summary["manual"], ["people"])
        self.assertTrue(summary["blocked"])  # requis manquant : on refuse
        self.assertEqual(self.context_file.read_text(), CONTEXT_YAML)
        text = "\n".join(summary["lines"])
        self.assertIn("données requises manquantes", text)
        self.assertIn("urls.local", text)

    def test_enable_sans_tty_refuse_avant_toute_modification(self):
        make_skill(self.root / "skills", "outil2", default=False,
                   contexts=("base",))
        with self.assertRaises(SystemExit) as ctx:
            self.enable("outil2", tty=False)
        message = str(ctx.exception)
        self.assertIn("requises", message)
        self.assertIn("urls.local", message)
        # Rien n'a été activé, rien n'a été écrit.
        self.assertFalse((self.config_dir / "skills.yaml").exists())
        self.assertEqual(self.context_file.read_text(), CONTEXT_YAML)

    def test_enable_sans_tty_recommandes_seuls_passent(self):
        self.context_file.write_text(
            '# conservé\nurls:\n  local: "http://localhost"\n'
            '  staging: ""\npeople:\n')
        make_skill(self.root / "skills", "outil2", default=False,
                   contexts=("base",))
        payload = self.enable("outil2", tty=False)
        self.assertEqual(payload["context_fill"]["missing"], ["urls.staging"])
        self.assertEqual(payload["context_fill"]["manual"], ["people"])
        self.assertIn("recommandées manquantes",
                      "\n".join(payload["lines"]))
        # Activé (aucun requis manquant), contexte inchangé.
        self.assertIn("outil2", (self.config_dir / "skills.yaml").read_text())
        self.assertIn("conservé", self.context_file.read_text())

    def test_non_scalaire_jamais_demande(self):
        summary, ask = self.fill(answers=["http://localhost", "https://s"])
        # « people » (liste) : pas de prompt, à compléter manuellement.
        self.assertEqual(len(ask.questions), 2)
        self.assertEqual(summary["manual"], ["people"])
        self.assertFalse(summary["blocked"])
        self.assertIn("manuellement", "\n".join(summary["lines"]))

    # ------------------------------------------------------ interactif

    def test_saisie_ecrit_et_preserve_le_commentaire(self):
        summary, _ = self.fill(answers=["http://localhost:8080", ""])
        self.assertEqual(summary["filled"], ["urls.local"])
        self.assertEqual(summary["skipped"], ["urls.staging"])
        self.assertFalse(summary["blocked"])
        text = self.context_file.read_text()
        self.assertIn('  local: "http://localhost:8080"', text)
        self.assertIn("# Contexte de test", text)
        self.assertEqual(load_yaml_file(self.context_file)["urls"]["staging"], "")

    def test_enable_interactif_remplit_le_contexte(self):
        make_skill(self.root / "skills", "outil2", default=False,
                   contexts=("base",))
        payload = self.enable("outil2", tty=True,
                              answers=["https://gitlab.example.org/p", ""])
        self.assertEqual(payload["context_fill"]["filled"], ["urls.local"])
        self.assertEqual(payload["context_fill"]["skipped"], ["urls.staging"])
        self.assertIn('local: "https://gitlab.example.org/p"',
                      self.context_file.read_text())

    def test_requis_saute_volontairement_est_signale_sans_refuser(self):
        summary, _ = self.fill(answers=["", ""])
        self.assertEqual(summary["skipped"], ["urls.local", "urls.staging"])
        self.assertFalse(summary["blocked"])  # saut explicite : avertissement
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
        self.assertFalse(summary["blocked"])

    def test_eof_avec_requis_restant_refuse(self):
        summary, ask = self.fill(answers=[None])
        # Une seule tentative, puis bascule : le requis restant bloque.
        self.assertEqual(len(ask.questions), 1)
        self.assertEqual(summary["missing"], ["urls.local", "urls.staging"])
        self.assertEqual(summary["manual"], ["people"])
        self.assertTrue(summary["blocked"])

    # ------------------------------------------ valeurs en sommeil

    def _sleep(self, path):
        text, _ = retire(self.context_file.read_text(), path, "2026-11-22")
        self.context_file.write_text(text)

    def _filled_context(self, extra=""):
        self.context_file.write_text(
            '# conservé\nurls:\n  local: "http://ancien"\n  staging: ""\n'
            f'people:\n{extra}')

    def test_reveil_scalaire_propose_la_valeur(self):
        self._filled_context()
        self._sleep("urls.local")
        summary, ask = self.fill(answers=["", ""])
        # La valeur en sommeil est proposée par défaut, réveillée sur Entrée.
        self.assertIn("http://ancien", ask.questions[0])
        self.assertEqual(summary["restored"], ["urls.local"])
        self.assertEqual(summary["skipped"], ["urls.staging"])
        text = self.context_file.read_text()
        self.assertIn('  local: "http://ancien"', text)
        self.assertNotIn("[retiré", text)

    def test_reveil_nouvelle_valeur_remplace(self):
        self._filled_context()
        self._sleep("urls.local")
        summary, _ = self.fill(answers=["http://nouveau", ""])
        self.assertEqual(summary["filled"], ["urls.local"])
        self.assertIn('  local: "http://nouveau"', self.context_file.read_text())

    def test_reveil_laisse_en_sommeil_sur_saut(self):
        self._filled_context()
        self._sleep("urls.local")
        summary, _ = self.fill(answers=["-", ""])
        self.assertEqual(summary["skipped"], ["urls.local", "urls.staging"])
        self.assertIn("[retiré", self.context_file.read_text())

    def test_reveil_bloc_entier(self):
        self._filled_context(extra='  - name: "X"\n    gitlab_username: "x"\n')
        self._sleep("people")
        summary, _ = self.fill(answers=["", ""])
        # Le bloc est réveillé en entier — jamais ses lignes une par une.
        self.assertEqual(summary["restored"], ["people"])
        text = self.context_file.read_text()
        self.assertNotIn("[retiré", text)
        self.assertIn('  - name: "X"', text)

    def test_extras_reveille_les_champs_de_liste(self):
        self._filled_context(
            extra='  - name: "X"\n    gitlab_username: "x1"\n'
                  '  - name: "Y"\n    gitlab_username: "y1"\n')
        self._sleep("people.gitlab_username")
        summary, ask = self.fill(answers=["", "", ""])
        # Un prompt par intervenant, libellé à l'appui.
        sleeping_prompts = [q for q in ask.questions if "gitlab_username" in q]
        self.assertEqual(len(sleeping_prompts), 2)
        self.assertIn("X", sleeping_prompts[0])
        self.assertEqual(summary["restored"], ["people.gitlab_username"] * 2)
        self.assertNotIn("[retiré", self.context_file.read_text())

    def test_extras_non_interactif_laissent_en_sommeil(self):
        self._filled_context(
            extra='  - name: "X"\n    gitlab_username: "x1"\n')
        self._sleep("people.gitlab_username")
        summary, ask = self.fill(interactive=False)
        self.assertEqual(ask.questions, [])
        self.assertEqual(summary["sleeping"], ["people.gitlab_username"])
        self.assertIn("en sommeil", "\n".join(summary["lines"]))
        self.assertIn("[retiré", self.context_file.read_text())

    # --------------------------------- mise en sommeil à la désactivation

    def test_disable_propose_la_remise_en_sommeil(self):
        self._filled_context()
        payload = self.enable("base", tty=True, answers=["o"], action="disable")
        text = self.context_file.read_text()
        self.assertIn("# [retiré", text)
        self.assertIn("urls] ", text)          # le bloc urls part en sommeil
        self.assertIn("# conservé", text)      # le reste du document intact
        self.assertIn("en sommeil", "\n".join(payload["lines"]))

    def test_disable_refus_ne_touche_rien(self):
        self._filled_context()
        payload = self.enable("base", tty=True, answers=["n"], action="disable")
        self.assertEqual(self.context_file.read_text(),
                         '# conservé\nurls:\n  local: "http://ancien"\n'
                         '  staging: ""\npeople:\n')
        self.assertIn("laissées en place", "\n".join(payload["lines"]))

    def test_disable_non_interactif_ne_touche_rien(self):
        self._filled_context()
        payload = self.enable("base", tty=False, action="disable")
        self.assertNotIn("[retiré", self.context_file.read_text())
        self.assertIn("laissées en place", "\n".join(payload["lines"]))

    def test_chemin_encore_porte_ne_bouge_pas(self):
        # urls.local est aussi déclaré par base2 (actif) : pas orpheline.
        make_context_fragment(self.root / "contexts", "base2", {
            "properties": {"urls": {"properties": {
                "local": {"type": "string"}}}},
            "x-required": ["urls.local"],
        }, default=True)
        self._filled_context()
        payload = self.enable("base", tty=True, answers=["o"], action="disable")
        self.assertNotIn("[retiré", self.context_file.read_text())
        self.assertNotIn("en sommeil", "\n".join(payload["lines"]))


if __name__ == "__main__":
    unittest.main()
