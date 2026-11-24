"""Tests de tools/cli/commands/lifecycle.py — flux `pair`.

Pourquoi : `boilersuit pair` propose d'ouvrir le lien d'appairage dans le
navigateur par défaut. Ces tests verrouillent deux points sensibles :
l'extraction du lien (la sortie de `opencode pair` contient aussi d'autres
URLs à ne pas ouvrir) et le repli propre quand le navigateur ne peut pas
être lancé (session SSH, runtime container sans navigateur) — le lien doit
alors être réaffiché pour une ouverture manuelle.
"""

import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cli.commands.lifecycle as lifecycle  # noqa: E402


SORTIE_PAIR = """
  Open a link to connect. Links work once and expire in 5 minutes.

  http://127.0.0.1:4096/auth/connect/nAo85zqkTuO4HHi-8-N0jQ

  Over SSH? Forward the port, then open the link on your machine:
  ssh -L 4096:127.0.0.1:4096 <host>
"""


class PairLinkTest(unittest.TestCase):
    def test_lien_extrait_de_la_sortie(self):
        self.assertEqual(
            lifecycle._pair_link(SORTIE_PAIR),
            "http://127.0.0.1:4096/auth/connect/nAo85zqkTuO4HHi-8-N0jQ",
        )

    def test_autres_urls_ignorees(self):
        """Seul le lien /auth/connect/ compte (doc, aide SSH, etc.)."""
        sortie = "Voir https://opencode.ai/docs\nhttp://127.0.0.1:1/auth/connect/tok\n"
        self.assertEqual(
            lifecycle._pair_link(sortie),
            "http://127.0.0.1:1/auth/connect/tok",
        )

    def test_ponctuation_et_codes_ansi_retires(self):
        sortie = "\x1b[4mhttps://exemple.test/auth/connect/abc.\x1b[0m"
        self.assertEqual(
            lifecycle._pair_link(sortie),
            "https://exemple.test/auth/connect/abc",
        )

    def test_aucun_lien(self):
        self.assertIsNone(lifecycle._pair_link("Over SSH? Forward the port."))
        self.assertIsNone(lifecycle._pair_link(""))


class ProposeOpenTest(unittest.TestCase):
    def _stdin(self, isatty):
        return mock.Mock(isatty=mock.Mock(return_value=isatty))

    def _propose(self, local=(False, "cause locale"), answer="y", isatty=True):
        with mock.patch.object(lifecycle.sys, "stdin", self._stdin(isatty)):
            with mock.patch("builtins.input", return_value=answer):
                with mock.patch.object(lifecycle.urlrelay, "open_url", return_value=local) as opener:
                    with redirect_stdout(io.StringIO()) as out:
                        lifecycle._propose_open("http://x/lien")
        return opener, out.getvalue()

    def test_sans_terminal_interactif_ne_pose_pas_la_question(self):
        with mock.patch.object(lifecycle.sys, "stdin", self._stdin(False)):
            with mock.patch("builtins.input", side_effect=AssertionError("question posée")):
                with mock.patch.object(lifecycle.urlrelay, "open_url") as opener:
                    lifecycle._propose_open("http://x")
        opener.assert_not_called()

    def test_ouverture_reussie(self):
        opener, out = self._propose(local=(True, "navigateur local"))
        self.assertIn("navigateur local", out)

    def test_echec_indique_la_cause_et_le_lien(self):
        """Sans navigateur ouvrable, la cause est donnée et le lien copiable."""
        _, out = self._propose(local=(False, "cause locale"))
        self.assertIn("cause locale", out)
        self.assertIn("http://x/lien", out)

    def test_reponse_negative_n_ouvre_rien(self):
        for answer in ("", "N", "n", "non"):
            opener, _ = self._propose(answer=answer)
            opener.assert_not_called()


class CmdPairTest(unittest.TestCase):
    def _run(self, code, output):
        fake_compose = mock.Mock()
        fake_compose.service_running.return_value = True
        fake_compose.exec_opencode_stream.return_value = (code, output)
        with mock.patch.object(lifecycle, "write_env", return_value=mock.Mock()):
            with mock.patch.object(lifecycle, "compose_for", return_value=fake_compose):
                with mock.patch.object(lifecycle, "_propose_open") as propose:
                    with redirect_stdout(io.StringIO()):
                        result = lifecycle.cmd_pair(Path("/projet"), [])
        return result, propose

    def test_lien_propose_a_l_ouverture(self):
        result, propose = self._run(0, SORTIE_PAIR)
        self.assertEqual(result, 0)
        propose.assert_called_once_with(
            "http://127.0.0.1:4096/auth/connect/nAo85zqkTuO4HHi-8-N0jQ"
        )

    def test_sans_lien_pas_de_proposition(self):
        result, propose = self._run(0, "pas de lien ici")
        self.assertEqual(result, 0)
        propose.assert_not_called()

    def test_erreur_de_pair_transmise(self):
        result, propose = self._run(2, SORTIE_PAIR)
        self.assertEqual(result, 2)
        propose.assert_not_called()


if __name__ == "__main__":
    unittest.main()
