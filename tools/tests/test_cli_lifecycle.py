"""Tests de tools/cli/commands/lifecycle.py — flux `pair`.

Pourquoi : `boilersuit pair` propose d'ouvrir le lien d'appairage dans le
navigateur par défaut. Ces tests verrouillent deux points sensibles :
l'extraction du lien (la sortie de `opencode pair` contient aussi d'autres
URLs à ne pas ouvrir) et le repli propre quand le navigateur ne peut pas
être lancé (session SSH, runtime container sans navigateur) — le lien doit
alors être réaffiché pour une ouverture manuelle.
"""

import io
import subprocess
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


class OpenInBrowserTest(unittest.TestCase):
    def test_succes(self):
        result = subprocess.CompletedProcess(["xdg-open"], 0)
        with mock.patch.object(lifecycle.subprocess, "run", return_value=result):
            self.assertEqual(lifecycle._open_in_browser("http://x"), (True, ""))

    def test_echec(self):
        result = subprocess.CompletedProcess(["xdg-open"], 3)
        with mock.patch.object(lifecycle.subprocess, "run", return_value=result):
            ok, cause = lifecycle._open_in_browser("http://x")
        self.assertFalse(ok)
        self.assertIn("code 3", cause)

    def test_xdg_open_absent(self):
        """Pas de xdg-open (runtime container, environnement sans navigateur)."""
        with mock.patch.object(
            lifecycle.subprocess, "run", side_effect=FileNotFoundError("xdg-open")
        ):
            ok, cause = lifecycle._open_in_browser("http://x")
        self.assertFalse(ok)
        self.assertIn("absent", cause)

    def test_toujours_vivant_apres_delai_suppose_succes(self):
        """Certains xdg-open restent bloqués sur le navigateur lancé."""
        with mock.patch.object(
            lifecycle.subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(["xdg-open"], 5),
        ):
            self.assertEqual(lifecycle._open_in_browser("http://x"), (True, ""))


class OpenViaHostRunnerTest(unittest.TestCase):
    def test_relais_appelle_l_alias_ouvrir_url(self):
        """Le relais passe par l'alias du catalogue projet, voie des sessions."""
        with mock.patch.object(
            lifecycle, "call_host_run", return_value=(True, "")
        ) as call:
            ok, _ = lifecycle._open_via_host_runner("http://x", mock.Mock(), Path("/projet"))
        self.assertTrue(ok)
        call.assert_called_once_with(
            mock.ANY,
            lifecycle.OPEN_URL_ALIAS,
            "/projet",
            {"url": "http://x"},
        )

    def test_relais_injoignable(self):
        with mock.patch.object(
            lifecycle, "call_host_run", side_effect=lifecycle.HostCallError("socket absent")
        ):
            ok, detail = lifecycle._open_via_host_runner("http://x", mock.Mock(), Path("/projet"))
        self.assertFalse(ok)
        self.assertIn("socket absent", detail)


class ProposeOpenTest(unittest.TestCase):
    def _stdin(self, isatty):
        return mock.Mock(isatty=mock.Mock(return_value=isatty))

    def _propose(self, local=(False, "cause locale"), relay=(False, "cause relais"),
                 answer="y", isatty=True):
        with mock.patch.object(lifecycle.sys, "stdin", self._stdin(isatty)):
            with mock.patch("builtins.input", return_value=answer):
                with mock.patch.object(lifecycle, "_open_in_browser", return_value=local) as opener:
                    with mock.patch.object(
                        lifecycle, "_open_via_host_runner", return_value=relay
                    ) as relay_call:
                        with redirect_stdout(io.StringIO()) as out:
                            lifecycle._propose_open("http://x/lien", mock.Mock(), Path("/projet"))
        return opener, relay_call, out.getvalue()

    def test_sans_terminal_interactif_ne_pose_pas_la_question(self):
        with mock.patch.object(lifecycle.sys, "stdin", self._stdin(False)):
            with mock.patch("builtins.input", side_effect=AssertionError("question posée")):
                with mock.patch.object(lifecycle, "_open_in_browser") as opener:
                    lifecycle._propose_open("http://x", mock.Mock(), Path("/projet"))
        opener.assert_not_called()

    def test_ouverture_locale_reussie(self):
        opener, relay_call, out = self._propose(local=(True, ""))
        self.assertIn("navigateur", out)
        relay_call.assert_not_called()

    def test_repli_sur_le_relais_host_runner(self):
        """xdg-open absent (mode container) : le relais host-runner prend la suite."""
        opener, relay_call, out = self._propose(
            local=(False, "xdg-open absent de cet environnement"), relay=(True, "")
        )
        self.assertIn("relais host-runner", out)
        relay_call.assert_called_once()

    def test_double_echec_indique_les_causes_et_le_lien(self):
        """Sans navigateur ouvrable, les causes sont données et le lien copiable."""
        _, _, out = self._propose(
            local=(False, "cause locale"), relay=(False, "cause relais")
        )
        self.assertIn("cause locale", out)
        self.assertIn("cause relais", out)
        self.assertIn("http://x/lien", out)

    def test_reponse_negative_n_ouvre_rien(self):
        for answer in ("", "N", "n", "non"):
            opener, relay_call, _ = self._propose(answer=answer)
            opener.assert_not_called()
            relay_call.assert_not_called()


class CmdPairTest(unittest.TestCase):
    def _run(self, code, output):
        fake_compose = mock.Mock()
        fake_compose.service_running.return_value = True
        fake_compose.exec_opencode_stream.return_value = (code, output)
        inst = mock.Mock()
        with mock.patch.object(lifecycle, "write_env", return_value=inst):
            with mock.patch.object(lifecycle, "compose_for", return_value=fake_compose):
                with mock.patch.object(lifecycle, "_propose_open") as propose:
                    with redirect_stdout(io.StringIO()):
                        result = lifecycle.cmd_pair(Path("/projet"), [])
        return result, propose

    def test_lien_propose_a_l_ouverture(self):
        result, propose = self._run(0, SORTIE_PAIR)
        self.assertEqual(result, 0)
        propose.assert_called_once()
        link, _inst, project_dir = propose.call_args.args
        self.assertEqual(
            link, "http://127.0.0.1:4096/auth/connect/nAo85zqkTuO4HHi-8-N0jQ"
        )
        self.assertEqual(project_dir, Path("/projet"))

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
