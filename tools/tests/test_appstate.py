"""Tests de project-runner/src/appstate.py — état du conteneur applicatif.

Pourquoi : avant cette détection, l'absence du conteneur `app` n'était
découverte qu'au premier `run`, avec un message nu (« Le conteneur app
n'est pas démarré. ») qui ne distinguait pas les causes. Ces tests
verrouillent le contrat de non-blocage : chaque situation a un état
normalisé, et le message dégradé explique ce qui reste possible et la
voie de retour au mode nominal — jamais une impasse.
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.paths import RUNNER_SRC_DIR  # noqa: E402

sys.path.insert(0, str(RUNNER_SRC_DIR))

import appstate  # noqa: E402


def _result(rc=0, out="", err=""):
    return mock.Mock(returncode=rc, stdout=out, stderr=err)


class AppContainerStateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def _with_stack(self):
        (self.repo / "compose.yaml").write_text("services:\n  app:\n    image: x\n")

    def _run_state(self, *results):
        with mock.patch.object(
            appstate.subprocess, "run", side_effect=list(results)
        ) as run:
            return appstate.app_container_state(self.repo), run

    def test_absent_sans_stack_compose(self):
        """Sans stack Compose, aucun appel Docker : ABSENT immédiat.

        Protège le cas d'un projet sans Docker du tout (mode dégradé
        permanent) qui ne doit pas déclencher de commandes en erreur.
        """
        (state, detail), run = self._run_state()
        self.assertEqual(state, appstate.ABSENT)
        self.assertIn("aucune stack Compose", detail)
        run.assert_not_called()

    def test_docker_introuvable(self):
        """Docker absent de la machine : UNAVAILABLE, pas une exception en cascade."""
        self._with_stack()
        with mock.patch.object(
            appstate.subprocess, "run", side_effect=FileNotFoundError()
        ):
            state, detail = appstate.app_container_state(self.repo)
        self.assertEqual(state, appstate.UNAVAILABLE)
        self.assertEqual(detail, "docker est introuvable")

    def test_compose_en_erreur(self):
        """Erreur Compose (daemon à l'arrêt, config cassée) : UNAVAILABLE avec la cause."""
        self._with_stack()
        (state, detail), _ = self._run_state(_result(rc=1, err="daemon not running"))
        self.assertEqual(state, appstate.UNAVAILABLE)
        self.assertEqual(detail, "daemon not running")

    def test_no_such_service_est_un_absent(self):
        """Compose récent refuse les services inconnus : c'est un ABSENT.

        Le mapper en UNAVAILABLE criait DOCKER INDISPONIBLE à tort sur une
        stack qui tourne — docker fonctionne, le service n'existe juste
        pas (constaté le 2026-11-26 sur la stack du poste
        d'opencode-boilersuit)."""
        self._with_stack()
        (state, detail), _ = self._run_state(
            _result(rc=1, err="no such service: app"))
        self.assertEqual(state, appstate.ABSENT)
        self.assertIn("aucun service app", detail)

    def test_en_marche(self):
        self._with_stack()
        (state, detail), _ = self._run_state(_result(out="abc123\n"))
        self.assertEqual(state, appstate.RUNNING)
        self.assertEqual(detail, "abc123")

    def test_arrete(self):
        """Service existant mais arrêté : STOPPED (différent de ABSENT).

        La distinction guide l'utilisateur : « arrêté » se démarre,
        « absent » ne s'invente pas."""
        self._with_stack()
        (state, detail), _ = self._run_state(
            _result(out=""), _result(out="def456\n")
        )
        self.assertEqual(state, appstate.STOPPED)
        self.assertIn("arrêté", detail)

    def test_service_app_inconnu(self):
        self._with_stack()
        (state, detail), _ = self._run_state(_result(out=""), _result(out=""))
        self.assertEqual(state, appstate.ABSENT)
        self.assertIn("aucun service app", detail)

    def test_ps_tous_etats_en_erreur(self):
        """Le second appel échoue aussi : UNAVAILABLE, jamais un état inventé."""
        self._with_stack()
        (state, detail), _ = self._run_state(
            _result(out=""), _result(rc=1, err="boom")
        )
        self.assertEqual(state, appstate.UNAVAILABLE)
        self.assertEqual(detail, "boom")


class DescribeTest(unittest.TestCase):
    def test_libelles_et_detail(self):
        self.assertEqual(appstate.describe(appstate.RUNNING, "abc"), "EN MARCHE (abc)")
        self.assertEqual(appstate.describe(appstate.STOPPED), "ARRÊTÉ")
        self.assertEqual(appstate.describe(appstate.UNAVAILABLE, "x"), "DOCKER INDISPONIBLE (x)")


class DegradedMessageTest(unittest.TestCase):
    def test_message_non_bloquant_et_actionnable(self):
        """Contrat du message vu par l'agent : état, mode dégradé, voie de sortie.

        Le message doit dire (1) pourquoi la commande ne part pas,
        (2) que la session reste utilisable, (3) comment revenir au mode
        nominal SANS que l'agent ne touche à la stack du projet."""
        msg = appstate.degraded_message(appstate.STOPPED, "service app arrêté")
        self.assertIn("ARRÊTÉ", msg)
        self.assertIn("Mode dégradé", msg)
        self.assertIn("docker compose up -d app", msg)
        self.assertIn("ne modifiez jamais les fichiers de la stack", msg)
        self.assertIn("à l'utilisateur", msg)


class ServiceConfigurableTest(unittest.TestCase):
    """Service et utilisateur du conteneur viennent des settings.

    Pourquoi : une stack qui nomme autrement son service (cas
    skill-distiller, service `skill-distiller`) ne devrait pas avoir à
    renommer son Compose pour être reconnue — la convention `app` est un
    défaut, pas une contrainte (clés APP_SERVICE / APP_USER de `.env.d`,
    alimentées par `write_env` depuis `app_container`).
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def _with_stack(self):
        (self.repo / "compose.yaml").write_text(
            "services:\n  skill-distiller:\n    image: x\n")

    def test_defauts_sans_reglage(self):
        with mock.patch.object(appstate.projects, "project_env", return_value={}):
            self.assertEqual(appstate.service_name(self.repo), "app")
            self.assertEqual(appstate.exec_user(self.repo), "app")

    def test_reglages_depassent_la_convention(self):
        env = {"APP_SERVICE": "skill-distiller", "APP_USER": "1000"}
        with mock.patch.object(appstate.projects, "project_env", return_value=env):
            self.assertEqual(appstate.service_name(self.repo), "skill-distiller")
            self.assertEqual(appstate.exec_user(self.repo), "1000")

    def test_detection_cible_le_service_configure(self):
        self._with_stack()
        env = {"APP_SERVICE": "skill-distiller"}
        with mock.patch.object(appstate.projects, "project_env", return_value=env):
            with mock.patch.object(
                appstate.subprocess, "run", side_effect=[_result(out="abc\n")]
            ) as run:
                state, detail = appstate.app_container_state(self.repo)
        self.assertEqual(state, appstate.RUNNING)
        self.assertEqual(
            run.call_args[0][0],
            ["docker", "compose", "ps", "-q", "skill-distiller"])

    def test_detail_nomme_le_service_configure(self):
        self._with_stack()
        env = {"APP_SERVICE": "skill-distiller"}
        with mock.patch.object(appstate.projects, "project_env", return_value=env):
            with mock.patch.object(
                appstate.subprocess, "run",
                side_effect=[_result(out=""), _result(out="")],
            ):
                state, detail = appstate.app_container_state(self.repo)
        self.assertEqual(state, appstate.ABSENT)
        self.assertIn("aucun service skill-distiller", detail)

    def test_message_degrade_nomme_le_service(self):
        msg = appstate.degraded_message(
            appstate.STOPPED, "service skill-distiller arrêté",
            service="skill-distiller")
        self.assertIn("docker compose up -d skill-distiller", msg)

    def test_env_trouve_via_chemin_resolu(self):
        """Un project_dir passé avec un symlink trouve son environnement.

        Non-régression : la comparaison de chemins à l'identique laissait
        un chemin non résolu retomber silencieusement sur les défauts
        (service `app`) — la détection ciblait alors le mauvais service.
        """
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env_dir = base / "env.d"
            env_dir.mkdir()
            real = base / "projet"
            real.mkdir()
            (env_dir / "x.env").write_text(
                f"OPENCODE_PROJECT={real}\nAPP_SERVICE=skill-distiller\n")
            link = base / "lien" / "projet"
            link.parent.mkdir()
            link.symlink_to(real)
            with mock.patch.object(appstate.projects, "env_dir",
                                  return_value=env_dir):
                self.assertEqual(
                    appstate.service_name(link), "skill-distiller")
                self.assertEqual(appstate.service_name(real), "skill-distiller")


class ComposeEnvArgsTest(unittest.TestCase):
    """La sonde Compose reçoit le `.env.d` quand la racine n'a pas de `.env`.

    Pourquoi : la stack du poste (compose.yaml de l'instance OpenCode)
    s'interpolate avec les variables de `.env.d/<id>.env`, que le lanceur
    bash source avant d'appeler Compose. La sonde appelait Compose à nu :
    interpolation cassée (« invalid spec: ... empty section between
    colons ») et état DOCKER INDISPONIBLE affiché au lieu d'ABSENT —
    friction du 2026-11-26, constatée sur opencode-boilersuit lui-même.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        (self.repo / "compose.yaml").write_text(
            "services:\n  app:\n    image: x\n")
        self.env_file = self.repo / "x.env"
        self.env_file.write_text("OPENCODE_PROJECT=%s\n" % self.repo)

    def _first_run_args(self):
        with mock.patch.object(
            appstate.projects, "find_env_file", return_value=self.env_file,
        ):
            with mock.patch.object(
                appstate.subprocess, "run",
                side_effect=[_result(out=""), _result(out="")],
            ) as run:
                appstate.app_container_state(self.repo)
        return run.call_args_list[0][0][0]

    def test_env_file_passe_sans_env_racine(self):
        args = self._first_run_args()
        self.assertEqual(
            args,
            ["docker", "compose", "--env-file", str(self.env_file),
             "ps", "-q", "app"])

    def test_env_racine_du_projet_fait_foi(self):
        """Avec un `.env` à la racine, pas de --env-file : il remplacerait
        l'interpolation autonome du projet."""
        (self.repo / ".env").write_text("X=1\n")
        args = self._first_run_args()
        self.assertEqual(args, ["docker", "compose", "ps", "-q", "app"])


if __name__ == "__main__":
    unittest.main()
