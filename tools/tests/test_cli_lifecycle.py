"""Tests de tools/cli/commands/lifecycle.py — flux `pair` et démarrage.

Pourquoi : `boilersuit pair` propose d'ouvrir le lien d'appairage dans le
navigateur par défaut. Ces tests verrouillent deux points sensibles :
l'extraction du lien (la sortie de `opencode pair` contient aussi d'autres
URLs à ne pas ouvrir) et le repli propre quand le navigateur ne peut pas
être lancé (session SSH, exécution dans l'image sans navigateur) — le lien doit
alors être réaffiché pour une ouverture manuelle.

Le prompt « continuer quand même ? » du démarrage (conteneur applicatif
absent) est verrouillé par AppDegradéPromptTest.
"""

import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cli.commands.lifecycle as lifecycle  # noqa: E402
import runner.lifecycle as runner_lifecycle  # noqa: E402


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


class AppDegradedPromptTest(unittest.TestCase):
    """Prompt « continuer quand même ? » quand le conteneur `app` est absent.

    Pourquoi : le conteneur applicatif est le mode nominal, mais son
    absence ne doit JAMAIS bloquer l'usage — le poste bascule en mode
    dégradé. Contrat verrouillé : en marche = aucune question ; réponse
    négative = arrêt explicite à la demande de l'utilisateur ; défaut,
    réponse vide ou hors TTY = continuation (scripts, CI, sous-agents).
    """

    def _confirm(self, state, answer):
        with mock.patch.object(
            lifecycle.appstate, "app_container_state", return_value=(state, "detail")
        ):
            with mock.patch.object(lifecycle, "ask", return_value=answer) as ask:
                with redirect_stdout(io.StringIO()) as out:
                    result = lifecycle._confirm_app_degraded(Path("/projet"))
        return result, ask, out.getvalue()

    def test_en_marche_ne_pose_pas_de_question(self):
        result, ask, _ = self._confirm(lifecycle.appstate.RUNNING, None)
        self.assertTrue(result)
        ask.assert_not_called()

    def test_absent_defaut_continue(self):
        result, _, out = self._confirm(lifecycle.appstate.STOPPED, "")
        self.assertTrue(result)
        self.assertIn("ARRÊTÉ", out)

    def test_reponse_negative_interrompt(self):
        for answer in ("n", "N", "non"):
            result, _, _ = self._confirm(lifecycle.appstate.ABSENT, answer)
            self.assertFalse(result, f"« {answer} » aurait dû interrompre")

    def test_hors_tty_ne_bloque_jamais(self):
        """ask() vaut None sans terminal : on continue, jamais de blocage."""
        result, _, _ = self._confirm(lifecycle.appstate.UNAVAILABLE, None)
        self.assertTrue(result)


class RestartRunnerRecycleTest(unittest.TestCase):
    """`restart` recycle les runners ET redémarre réellement le service.

    Pourquoi (deux angles morts constatés le 2026-11-26, après le merge du
    conteneur applicatif paramétrable) :
    - sans arrêt préalable, `start_runner` trouvait les relais « déjà
      démarrés » et conservait l'ancien processus — le runner de
      skill-distiller visait encore le service `app` codé en dur ;
    - `up` seul est idempotent sur un conteneur en marche : le socket du
      runner, monté comme fichier, gardait l'ancien inode après recréation
      et les proxies MCP perdaient leur backend (« process exited with
      code 0 »). L'ordre vérifié ici : vérification de l'image (version
      épinglée), arrêt des runners, arrêt du service, démarrage des
      runners (sockets neufs), puis up (montage).
    """

    def _restart(self):
        calls = []
        fake_compose = mock.Mock()
        fake_compose.service_exists.return_value = True

        def record_compose(name):
            def _call(*args):
                calls.append(name)
                return mock.Mock(returncode=0)
            return _call

        fake_compose.build = record_compose("build")
        fake_compose.stop_all = record_compose("stop_all")
        fake_compose.up = record_compose("up")

        def record(name, result=True):
            def _call(_inst):
                calls.append(name)
                return result
            return _call

        with mock.patch.object(lifecycle, "write_env", return_value=mock.Mock()), \
                mock.patch.object(lifecycle, "sync_common_config"), \
                mock.patch.object(lifecycle, "compose_for", return_value=fake_compose), \
                mock.patch.object(lifecycle, "active_module_names",
                                  return_value={"boilersuit/project-runner",
                                                "boilersuit/host-runner"}), \
                mock.patch.object(lifecycle, "socket_mount_problem", return_value=None), \
                mock.patch.object(lifecycle, "stop_runner", record("stop_runner")), \
                mock.patch.object(lifecycle, "stop_host_runner", record("stop_host_runner")), \
                mock.patch.object(lifecycle, "start_runner",
                                  record("start_runner", runner_lifecycle.RelayStart(True, True))), \
                mock.patch.object(lifecycle, "start_host_runner",
                                  record("start_host_runner", runner_lifecycle.RelayStart(True, True))), \
                mock.patch.object(lifecycle, "wait_for_server", return_value=True), \
                mock.patch.object(lifecycle, "check_modules", return_value=0), \
                redirect_stdout(io.StringIO()):
            result = lifecycle.cmd_restart(Path("/projet"))
        return result, calls

    def test_ordre_arret_runners_service_puis_demarrage(self):
        result, calls = self._restart()
        self.assertEqual(result, 0)
        self.assertEqual(
            calls,
            ["build", "stop_runner", "stop_host_runner", "stop_all",
             "start_runner", "start_host_runner", "up"])


class StartImageEpingleeTest(unittest.TestCase):
    """`start` sert toujours l'image du Dockerfile courant.

    Non-régression (2026-12-23) : `start` réutilisait l'image déjà
    construite — une réinstallation sur une machine déjà équipée servait
    l'ancienne version (2.3.2 servie alors que le dépôt épinglait 2.6.7).
    Contrats : le build (version épinglée + modules) précède le `up`, et
    un conteneur déjà en marche est remis à niveau — up après build —
    jamais laissé tel quel.
    """

    def _start(self, running: bool):
        calls = []
        fake_compose = mock.Mock()
        fake_compose.service_running.return_value = running

        def record(name, result):
            def _call(*args):
                calls.append(name)
                return result
            return _call

        fake_compose.build = record("build", mock.Mock(returncode=0))
        fake_compose.up = record("up", mock.Mock(returncode=0))

        with mock.patch.object(lifecycle, "_confirm_app_degraded", return_value=True), \
                mock.patch.object(lifecycle, "write_env", return_value=mock.Mock()), \
                mock.patch.object(lifecycle, "sync_common_config"), \
                mock.patch.object(lifecycle, "check_env_variables", return_value=False), \
                mock.patch.object(lifecycle, "_warn_if_foreign_container"), \
                mock.patch.object(lifecycle, "compose_for", return_value=fake_compose), \
                mock.patch.object(lifecycle, "active_module_names", return_value=[]), \
                mock.patch.object(lifecycle, "init_project_home"), \
                mock.patch.object(lifecycle, "wait_for_server", return_value=True), \
                mock.patch.object(lifecycle, "check_modules", return_value=0), \
                redirect_stdout(io.StringIO()):
            result = lifecycle.cmd_start(Path("/projet"))
        return result, calls

    def test_build_avant_up(self):
        result, calls = self._start(running=False)
        self.assertEqual(result, 0)
        self.assertEqual(calls, ["build", "up"])

    def test_conteneur_en_marche_remis_a_niveau(self):
        result, calls = self._start(running=True)
        self.assertEqual(result, 0)
        self.assertEqual(calls, ["build", "up"])


class CheckRunnerSocketsTest(unittest.TestCase):
    """`start`/`restart` refusent de monter un chemin qui n'est pas un socket.

    Non-régression (2026-12-26, instance test-c6bdf2) : les deux sockets
    d'instance étaient des répertoires vides (piège du bind-mount Docker)
    et le démarrage est allé au bout — les MCP mouraient ensuite en
    « connect EACCES », sans lien avec l'état du conteneur applicatif.
    Contrats : le contrôle intervient avant le montage (up jamais appelé
    sur un socket invalide) et indique la réparation (stop puis start).
    """

    def _inst(self):
        return mock.Mock(
            runner_socket=Path("/home/x/opencode-home/i/project-runner.sock"),
            host_runner_socket=Path("/home/x/opencode-home/i/host-runner.sock"),
            project_dir=Path("/projet"),
        )

    def _check(self, problem, active):
        sortie = io.StringIO()
        with mock.patch.object(lifecycle, "active_module_names", return_value=active), \
                mock.patch.object(lifecycle, "socket_mount_problem",
                                  return_value=problem) as fake, \
                redirect_stdout(sortie):
            ok = lifecycle._check_runner_sockets(self._inst())
        return ok, sortie.getvalue(), fake

    def test_vrais_sockets_passe(self):
        ok, _, fake = self._check(None, {"boilersuit/project-runner",
                                         "boilersuit/host-runner"})
        self.assertTrue(ok)
        self.assertEqual(fake.call_count, 2)

    def test_probleme_refuse_et_indique_la_reparation(self):
        ok, sortie, _ = self._check(
            "est un répertoire (piège du bind-mount Docker)",
            {"boilersuit/project-runner", "boilersuit/host-runner"})
        self.assertFalse(ok)
        self.assertIn("Réparation", sortie)
        self.assertIn(f"stop {Path('/projet')}", sortie)
        self.assertIn(f"start {Path('/projet')}", sortie)

    def test_module_inactif_non_controle(self):
        """Ni runner ni montage : un module inactif n'appelle pas le contrôle."""
        ok, _, fake = self._check("est un répertoire", set())
        self.assertTrue(ok)
        fake.assert_not_called()

    def test_start_refuse_avant_up(self):
        calls = []
        fake_compose = mock.Mock()
        fake_compose.service_running.return_value = False

        def record(name):
            def _call(*args):
                calls.append(name)
                return mock.Mock(returncode=0)
            return _call

        fake_compose.build = record("build")
        fake_compose.up = record("up")

        with mock.patch.object(lifecycle, "_confirm_app_degraded", return_value=True), \
                mock.patch.object(lifecycle, "write_env", return_value=mock.Mock()), \
                mock.patch.object(lifecycle, "sync_common_config"), \
                mock.patch.object(lifecycle, "check_env_variables", return_value=False), \
                mock.patch.object(lifecycle, "compose_for", return_value=fake_compose), \
                mock.patch.object(lifecycle, "active_module_names",
                                  return_value={"boilersuit/project-runner",
                                                "boilersuit/host-runner"}), \
                mock.patch.object(lifecycle, "start_runner",
                                  return_value=runner_lifecycle.RelayStart(True, False)), \
                mock.patch.object(lifecycle, "start_host_runner",
                                  return_value=runner_lifecycle.RelayStart(True, False)), \
                mock.patch.object(lifecycle, "socket_mount_problem",
                                  return_value="est un répertoire (piège du bind-mount Docker)"), \
                redirect_stdout(io.StringIO()):
            result = lifecycle.cmd_start(Path("/projet"))

        self.assertEqual(result, 1)
        self.assertEqual(calls, [])  # ni build, ni up : rien n'est monté


class StartSocketsRemontesTest(unittest.TestCase):
    """`start` remonte les sockets neufs quand un relais a été (re)démarré.

    Non-régression (2026-12-26, instance test-c6bdf2) : les relais
    tournaient sans socket et le conteneur OpenCode était déjà en marche.
    Le relais relancé crée un socket neuf, mais un conteneur en marche
    garde ses bind mounts d'origine (l'ancien inode) : ses proxys MCP
    restent cassés tant qu'il n'est pas recréé. L'arrêt du service avant
    le `up` remonte les sockets neufs — ce que faisait la réparation
    manuelle « stop puis start », désormais automatique.
    """

    def _start(self, started: bool):
        calls = []
        fake_compose = mock.Mock()
        fake_compose.service_running.return_value = True

        def record(name, result):
            def _call(*args):
                calls.append(name)
                return result
            return _call

        fake_compose.build = record("build", mock.Mock(returncode=0))
        fake_compose.stop_all = record("stop_all", mock.Mock(returncode=0))
        fake_compose.up = record("up", mock.Mock(returncode=0))

        start_result = runner_lifecycle.RelayStart(True, started)
        with mock.patch.object(lifecycle, "_confirm_app_degraded", return_value=True), \
                mock.patch.object(lifecycle, "write_env", return_value=mock.Mock()), \
                mock.patch.object(lifecycle, "sync_common_config"), \
                mock.patch.object(lifecycle, "check_env_variables", return_value=False), \
                mock.patch.object(lifecycle, "_warn_if_foreign_container"), \
                mock.patch.object(lifecycle, "compose_for", return_value=fake_compose), \
                mock.patch.object(lifecycle, "active_module_names",
                                  return_value={"boilersuit/project-runner",
                                                "boilersuit/host-runner"}), \
                mock.patch.object(lifecycle, "socket_mount_problem", return_value=None), \
                mock.patch.object(lifecycle, "start_runner", return_value=start_result), \
                mock.patch.object(lifecycle, "start_host_runner", return_value=start_result), \
                mock.patch.object(lifecycle, "init_project_home"), \
                mock.patch.object(lifecycle, "wait_for_server", return_value=True), \
                mock.patch.object(lifecycle, "check_modules", return_value=0), \
                redirect_stdout(io.StringIO()):
            result = lifecycle.cmd_start(Path("/projet"))
        return result, calls

    def test_relais_redemarre_remonte_les_sockets(self):
        result, calls = self._start(started=True)
        self.assertEqual(result, 0)
        # stop_all avant up : les bind mounts suivent les sockets neufs.
        self.assertEqual(calls, ["build", "stop_all", "up"])

    def test_relais_intact_ne_touche_pas_au_service(self):
        result, calls = self._start(started=False)
        self.assertEqual(result, 0)
        self.assertEqual(calls, ["build", "up"])


if __name__ == "__main__":
    unittest.main()
