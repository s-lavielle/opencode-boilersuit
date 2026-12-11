#!/usr/bin/env python3
"""Tests de l'assistant de saisie du contexte à l'activation (fill).

Pourquoi ces tests : ils protègent le contrat « ne demander que ce qui
manque ou ce qui mérite une décision » — une valeur **déjà active** est
signalée avec sa valeur et **jamais demandée** (non-régression
2026-12-11 : la confirmation muette d'une donnée connue, une série
d'`Entrée` sans information), une valeur **désactivée** n'est
réactivée que sur décision explicite (non-régression : le réveil
silencieux de fin de parcours), un requis ne peut être sauté (rempli ou
**abandon**), et un abandon interrompt **sans rien modifier** (ni
contexte, ni activation — décision 2026-11-23). `--review` reprend
l'ancien repassage complet.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_project_settings_fill.py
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
from project_settings import fill as fill_mod  # noqa: E402
from project_settings.edit import retire  # noqa: E402
from project_settings.yaml import load_yaml_file  # noqa: E402
from tests.test_assets_cli import make_skill  # noqa: E402
from tests.test_settings_config import make_settings_fragment  # noqa: E402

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
        self.settings_file = self.config_dir / "project-settings.yaml"
        self.settings_file.write_text(CONTEXT_YAML)
        for family in ("modules", "rules", "skills", "settings"):
            (root / family).mkdir()
        make_settings_fragment(root / "settings", "base", BASE_SCHEMA,
                              default=True)
        make_skill(root / "skills", "outil", default=False, settings=("base",))
        self.root = root

    def tearDown(self):
        self._tmp.cleanup()

    def snap(self):
        return load_snapshot(str(self.config_dir), self.root / "modules",
                             self.root / "skills", self.root / "rules",
                             self.root / "settings")

    def fill(self, answers=(), interactive=True, review=False):
        ask = FakeAsk(answers)
        with mock.patch.object(fill_mod, "ask", ask):
            summary = fill_mod.fill_for_enable(
                self.snap(), {("skill", "outil")}, interactive=interactive,
                review=review)
        return summary, ask

    def enable(self, name, *, tty, answers=(), action="enable", review=False):
        """cmd_enable/disable avec TTY simulé et saisie jouée (jamais
        d'entrée réelle dans un test)."""
        ask = FakeAsk(answers)
        with mock.patch("common.prompt.interactive", return_value=tty), \
                mock.patch.object(fill_mod, "ask", ask):
            command = (asset_cli.cmd_enable if action == "enable"
                       else asset_cli.cmd_disable)
            return command(
                argparse.Namespace(config_dir=str(self.config_dir), json=False,
                                   cascade=False, review=review,
                                   names=[name], type="all"),
                self.snap())

    def _filled_context(self, extra=""):
        self.settings_file.write_text(
            '# conservé\nurls:\n  local: "http://ancien"\n  staging: "https://s"\n'
            f'people:\n{extra}')

    # ------------------------------------------------------- collecte

    def test_review_passe_toutes_les_valeurs(self):
        entries = fill_mod.review_entries(self.snap(), {("skill", "outil")})
        paths = [(entry.path, required, entry.recommended)
                 for entry, required in entries]
        self.assertEqual(paths, [
            ("urls.local", True, False),
            ("urls.staging", False, True),
            ("people", False, True),
            ("people.gitlab_username", False, False),
            ("people.name", False, False),
        ])

    def test_chemins_apportes_transitivement(self):
        snap = self.snap()
        nodes = snap.graph.closure_down({("skill", "outil")})
        required, recommended = fill_mod.brought_paths(snap, nodes)
        self.assertEqual([e.path for e in required], ["urls.local"])
        self.assertEqual([e.path for e in recommended],
                         ["urls.staging", "people"])
        self.assertIn("environnement local", required[0].description)

    # ------------------------------------------------- assistant interactif

    def test_valeurs_remplies_signalees_sans_prompt(self):
        # Non-régression (2026-12-11) : une valeur déjà active n'est
        # jamais demandée — elle est signalée avec sa valeur.
        self._filled_context(extra='  - name: "X"\n    gitlab_username: "x1"\n')
        summary, ask = self.fill(answers=[])
        self.assertEqual(ask.questions, [])
        self.assertEqual(summary["already"], [
            ("urls.local", "", "http://ancien"),
            ("urls.staging", "", "https://s"),
            ("people", "", "liste ou objet"),
            ("people.gitlab_username", "X", "x1"),
            ("people.name", "X", "X"),
        ])
        self.assertEqual(summary["lines"], [
            "settings du projet : déjà renseignées, conservées — "
            "urls.local = « http://ancien », "
            "urls.staging = « https://s », "
            "people (liste ou objet), "
            "people.gitlab_username (élément « X ») = « x1 », "
            "people.name (élément « X ») = « X »"])
        self.assertEqual(self.settings_file.read_text(),
                         '# conservé\nurls:\n  local: "http://ancien"\n'
                         '  staging: "https://s"\npeople:\n'
                         '  - name: "X"\n    gitlab_username: "x1"\n')

    def test_review_repasse_meme_les_valeurs_remplies(self):
        # --review reprend l'ancien assistant complet : chaque valeur
        # existante est proposée comme valeur antérieure. Seule
        # exception, inchangée : une liste renseignée ne se saisit pas
        # au prompt — elle est signalée.
        self._filled_context(extra='  - name: "X"\n    gitlab_username: "x1"\n')
        summary, ask = self.fill(answers=["", "", "", ""], review=True)
        self.assertEqual(len(ask.questions), 4)
        self.assertEqual(len(summary["kept"]), 4)
        self.assertEqual(summary["lines"], [
            "settings du projet : déjà renseignées, conservées — "
            "people (liste ou objet)",
            "settings du projet : valeurs confirmées — urls.local, "
            "urls.staging, people.gitlab_username, people.name"])
        self.assertEqual(self.settings_file.read_text(),
                         '# conservé\nurls:\n  local: "http://ancien"\n'
                         '  staging: "https://s"\npeople:\n'
                         '  - name: "X"\n    gitlab_username: "x1"\n')

    def test_valeur_existante_proposee_comme_defaut_en_review(self):
        self._filled_context()
        summary, ask = self.fill(answers=["", "", ""], review=True)
        self.assertIn("valeur antérieure [« http://ancien »]", ask.questions[0])
        self.assertEqual(summary["kept"][:2], ["urls.local", "urls.staging"])

    def test_non_scalaire_rempli_signale(self):
        # Une liste renseignée ne se saisit pas au prompt : signalée,
        # jamais silencieuse, jamais demandée.
        self._filled_context(extra='  - name: "X"\n')
        summary, ask = self.fill(answers=[])
        self.assertIn(("people", "", "liste ou objet"), summary["already"])
        self.assertIn("people (liste ou objet)", summary["lines"][0])
        self.assertEqual(ask.questions, [])

    def test_nouvelle_valeur_saisie(self):
        summary, _ = self.fill(answers=["m", "http://localhost", ""])
        self.assertEqual(summary["filled"], ["urls.local"])
        self.assertEqual(summary["skipped"], ["urls.staging"])
        self.assertIn('  local: "http://localhost"',
                      self.settings_file.read_text())
        self.assertIn("# Contexte de test", self.settings_file.read_text())

    def test_requis_ne_se_saute_pas(self):
        summary, ask = self.fill(answers=["", "m", "http://obtenu", ""])
        # Première réponse vide sur un requis : redemandée, jamais sautée.
        self.assertEqual(len(ask.questions), 4)
        self.assertIn("obligatoire", ask.questions[1])
        self.assertIn("nouvelle valeur", ask.questions[2])
        self.assertEqual(summary["filled"], ["urls.local"])

    def test_abandon_ne_modifie_rien(self):
        before = self.settings_file.read_text()
        summary, _ = self.fill(answers=["a"])
        self.assertTrue(summary["aborted"])
        self.assertIn("aucune modification", summary["lines"][-1])
        self.assertEqual(self.settings_file.read_text(), before)

    def test_abandon_apres_saisie_ne_modifie_rien(self):
        # Transactionnel : une valeur tapée puis un abandon = rien du tout.
        before = self.settings_file.read_text()
        summary, _ = self.fill(answers=["m", "http://perdu", "a"])
        self.assertTrue(summary["aborted"])
        self.assertEqual(self.settings_file.read_text(), before)

    def test_requis_non_saisissable_interrompt(self):
        entry = fill_mod.Entry("urls.production", True, ["base"], "", True)
        summary = fill_mod.fill_settings(self.settings_file, [(entry, True)])
        self.assertTrue(summary["aborted"])
        self.assertIn("non saisissable", summary["lines"][0])
        self.assertEqual(self.settings_file.read_text(), CONTEXT_YAML)

    def test_non_saisissables_signales(self):
        summary, ask = self.fill(
            answers=["m", "http://l", "m", "https://s"])
        # 2 valeurs × (prompt + sous-saisie) ; people et champs sans clé
        # ne sont jamais demandés.
        self.assertEqual(len(ask.questions), 4)
        self.assertEqual(summary["manual"],
                         ["people", "people.gitlab_username", "people.name"])
        self.assertIn("manuellement", "\n".join(summary["lines"]))

    def test_champ_de_liste_un_prompt_par_element(self):
        # Valeur manquante dans chaque intervenant : un prompt par
        # élément ; les valeurs renseignées sont signalées, pas demandées.
        self._filled_context(
            extra='  - name: "X"\n    gitlab_username: ""\n'
                  '  - name: "Y"\n    gitlab_username: ""\n')
        summary, ask = self.fill(answers=["", ""])
        by_path = [q for q in ask.questions if "gitlab_username" in q]
        self.assertEqual(len(by_path), 2)
        self.assertIn("« X »", by_path[0])
        self.assertIn("« Y »", by_path[1])
        self.assertEqual(summary["skipped"], ["people.gitlab_username",
                                              "people.gitlab_username"])
        self.assertIn(("people.name", "X", "X"), summary["already"])
        self.assertIn(("people.name", "Y", "Y"), summary["already"])

    # ------------------------------------------------- grammaire des touches

    def test_grammaire_des_touches(self):
        self._filled_context()
        summary, ask = self.fill(answers=["", "", ""], review=True)
        # Valeur antérieure, requise : garder / modifier / abandon.
        self.assertIn("valeur antérieure [« http://ancien »]", ask.questions[0])
        self.assertIn("Entrée = garder, m = modifier, "
                      "a = abandonner l'activation", ask.questions[0])
        # Recommandée : la touche v = vide s'ajoute.
        self.assertIn("v = vide", ask.questions[1])
        self.assertEqual(summary["kept"][:2], ["urls.local", "urls.staging"])

    def test_m_modifie_la_valeur(self):
        self._filled_context()
        summary, _ = self.fill(answers=["m", "http://nouveau", "", ""],
                               review=True)
        self.assertEqual(summary["filled"], ["urls.local"])
        self.assertIn('  local: "http://nouveau"',
                      self.settings_file.read_text())

    def test_v_vide_efface_ancienne_valeur(self):
        # `v` n'existe que sur les non requis : il efface réellement
        # l'ancienne valeur (elle redevient absente).
        self._filled_context()
        summary, _ = self.fill(answers=["", "v"], review=True)
        self.assertEqual(summary["skipped"][:1], ["urls.staging"])
        self.assertIn('  staging: ""', self.settings_file.read_text())

    def test_v_refuse_sur_requis(self):
        self._filled_context()
        summary, ask = self.fill(answers=["v", "", ""], review=True)
        self.assertIn("valeur obligatoire", ask.questions[1])
        self.assertEqual(summary["kept"][:1], ["urls.local"])

    def test_touche_inconnue_rappelle_les_touches(self):
        summary, ask = self.fill(answers=["x", "m", "http://valide", "", ""])
        self.assertIn("touches : Entrée, m, a", ask.questions[1])
        self.assertEqual(summary["filled"], ["urls.local"])

    # ------------------------------------------ valeurs désactivées

    def test_valeur_desactivee_reactivee_sur_entree(self):
        # Non-régression (2026-12-11) : une valeur désactivée n'est
        # réactivée que sur décision — le prompt le dit, `Entrée` la
        # fait revenir. L'ancien réveil silencieux de fin de parcours a
        # disparu.
        self._filled_context()
        text, _ = retire(self.settings_file.read_text(), "urls.local",
                         "2026-11-23")
        self.settings_file.write_text(text)
        summary, ask = self.fill(answers=[""])
        self.assertIn("valeur désactivée 2026-11-23 [« http://ancien »]",
                      ask.questions[0])
        self.assertIn("Entrée = réactiver", ask.questions[0])
        self.assertEqual(summary["restored"],
                         [("urls.local", "", "http://ancien")])
        self.assertIn("valeurs réactivées", "\n".join(summary["lines"]))
        # Réactivée : la valeur revient, marquage effacé, fichier écrit.
        text = self.settings_file.read_text()
        self.assertNotIn("[désactivée", text)
        self.assertIn('  local: "http://ancien"', text)

    def test_valeur_desactivee_modifiee_par_m(self):
        self._filled_context()
        text, _ = retire(self.settings_file.read_text(), "urls.local",
                         "2026-11-23")
        self.settings_file.write_text(text)
        summary, _ = self.fill(answers=["m", "http://nouveau"])
        self.assertEqual(summary["filled"], ["urls.local"])
        text = self.settings_file.read_text()
        self.assertNotIn("[désactivée", text)
        self.assertIn('  local: "http://nouveau"', text)

    def test_valeur_desactivee_laissee_de_cote(self):
        # `v` sur une valeur désactivée (non requise) : elle reste en
        # sommeil, reproposée à la réactivation du fragment.
        self._filled_context()
        text, _ = retire(self.settings_file.read_text(), "urls.staging",
                         "2026-11-23")
        self.settings_file.write_text(text)
        summary, ask = self.fill(answers=["v"])
        self.assertIn("v = laisser de côté", ask.questions[0])
        self.assertEqual(summary["skipped"], ["urls.staging"])
        self.assertIn("[désactivée", self.settings_file.read_text())

    def test_abandon_laisse_valeurs_desactivees_intactes(self):
        self._filled_context()
        text, _ = retire(self.settings_file.read_text(), "urls.local",
                         "2026-11-23")
        self.settings_file.write_text(text)
        summary, _ = self.fill(answers=["a"])
        self.assertTrue(summary["aborted"])
        self.assertIn("[désactivée", self.settings_file.read_text())

    # ------------------------------------------------- sans interaction

    def test_enable_sans_tty_refuse_avant_toute_modification(self):
        make_skill(self.root / "skills", "outil2", default=False,
                   settings=("base",))
        with self.assertRaises(SystemExit) as ctx:
            self.enable("outil2", tty=False)
        message = str(ctx.exception)
        self.assertIn("requises", message)
        self.assertIn("urls.local", message)
        # Rien n'a été activé, rien n'a été écrit.
        self.assertFalse((self.config_dir / "skills.yaml").exists())
        self.assertEqual(self.settings_file.read_text(), CONTEXT_YAML)

    def test_enable_sans_tty_recommandes_seuls_passent(self):
        self.settings_file.write_text(
            '# conservé\nurls:\n  local: "http://localhost"\n'
            '  staging: ""\npeople:\n')
        make_skill(self.root / "skills", "outil2", default=False,
                   settings=("base",))
        payload = self.enable("outil2", tty=False)
        self.assertEqual(payload["settings_fill"]["missing"], ["urls.staging"])
        self.assertIn("recommandées non renseignées",
                      "\n".join(payload["lines"]))
        # Activé (aucun requis manquant), contexte inchangé.
        self.assertIn("outil2", (self.config_dir / "skills.yaml").read_text())
        self.assertIn("conservé", self.settings_file.read_text())

    def test_enable_abandon_interrompt_sans_effet(self):
        make_skill(self.root / "skills", "outil2", default=False,
                   settings=("base",))
        before = self.settings_file.read_text()
        with self.assertRaises(SystemExit) as ctx:
            self.enable("outil2", tty=True, answers=["a"])
        self.assertIn("interrompue", str(ctx.exception))
        self.assertFalse((self.config_dir / "skills.yaml").exists())
        self.assertEqual(self.settings_file.read_text(), before)

    def test_enable_interactif_remplit_le_contexte(self):
        make_skill(self.root / "skills", "outil2", default=False,
                   settings=("base",))
        payload = self.enable("outil2", tty=True,
                              answers=["m", "https://gitlab.example.org/p", ""])
        self.assertEqual(payload["settings_fill"]["filled"], ["urls.local"])
        self.assertIn('local: "https://gitlab.example.org/p"',
                      self.settings_file.read_text())

    # --------------------------------- mise à l'écart à la désactivation

    def test_disable_propose_le_retrait_des_valeurs_desactivees(self):
        self._filled_context()
        payload = self.enable("base", tty=True, answers=["o"], action="disable")
        text = self.settings_file.read_text()
        self.assertIn("# [désactivée", text)
        self.assertIn("urls] ", text)          # le bloc urls part
        self.assertIn("# conservé", text)      # le reste du document intact
        self.assertIn("désactivées retirées", "\n".join(payload["lines"]))

    def test_disable_refus_ne_touche_rien(self):
        self._filled_context()
        payload = self.enable("base", tty=True, answers=["n"], action="disable")
        self.assertNotIn("[désactivée", self.settings_file.read_text())
        self.assertIn("laissées en place", "\n".join(payload["lines"]))

    def test_disable_non_interactif_ne_touche_rien(self):
        self._filled_context()
        payload = self.enable("base", tty=False, action="disable")
        self.assertNotIn("[désactivée", self.settings_file.read_text())
        self.assertIn("laissées en place", "\n".join(payload["lines"]))

    def test_chemin_encore_porte_ne_bouge_pas(self):
        # urls.local et urls.staging sont aussi déclarés par base2 (actif) :
        # rien n'est orphelin, rien ne bouge.
        make_settings_fragment(self.root / "settings", "base2", {
            "properties": {"urls": {"properties": {
                "local": {"type": "string"},
                "staging": {"type": ["string", "null"]}}}},
            "x-required": ["urls.local"],
        }, default=True)
        self._filled_context()
        payload = self.enable("base", tty=True, answers=["o"], action="disable")
        self.assertNotIn("[désactivée", self.settings_file.read_text())
        self.assertNotIn("désactivées", "\n".join(payload["lines"]))


if __name__ == "__main__":
    unittest.main()
