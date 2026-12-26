"""Tests de tools/runner/lifecycle.py (backend container, mode nominal unique)."""

import os
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.paths import OUTILLAGE_IMAGE, REPO_ROOT, RUNNER_SRC_DIR  # noqa: E402
from instance.identity import make_instance  # noqa: E402
import runner.lifecycle as lifecycle  # noqa: E402


class RemoveSocketTest(unittest.TestCase):
    def test_fichier_supprime(self):
        with tempfile.TemporaryDirectory() as tmp:
            socket_path = Path(tmp) / "runner.sock"
            socket_path.write_text("")
            lifecycle._remove_socket(socket_path)
            self.assertFalse(socket_path.exists())

    def test_piege_bind_mount(self):
        """Non-régression : un répertoire à la place du socket doit être effacé.

        Quand le runner n'a jamais tourné au démarrage du conteneur, Docker
        crée un répertoire root-owned à la place du fichier socket. Ce chemin
        exécutait `shutil.rmtree` sans que `shutil` soit importé (NameError au
        lieu de nettoyer) — découvert pendant l'isolation container
        (feature/runtime-container), qui exerce ce cas.
        """
        with tempfile.TemporaryDirectory() as tmp:
            socket_path = Path(tmp) / "runner.sock"
            socket_path.mkdir()
            (socket_path / "interieur").write_text("x")
            lifecycle._remove_socket(socket_path)
            self.assertFalse(socket_path.exists())


class SocketMountProblemTest(unittest.TestCase):
    """Un vrai socket est attendu à ce chemin : tout écart est décrit.

    Non-régression (2026-12-26, instance test-c6bdf2) : piège du
    bind-mount Docker — le socket absent à la création du conteneur devient
    un répertoire root-owned monté, et les proxys MCP échouent en « connect
    EACCES » (le noyau teste le droit d'écriture de l'inode avant le type
    de fichier). Le diagnostic doit distinguer répertoire / fichier /
    absent pour guider la réparation avant le montage.
    """

    def test_vrai_socket_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            socket_path = Path(tmp) / "runner.sock"
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.addCleanup(server.close)
            server.bind(str(socket_path))
            self.assertIsNone(lifecycle.socket_mount_problem(socket_path))

    def test_piege_bind_mount(self):
        with tempfile.TemporaryDirectory() as tmp:
            socket_path = Path(tmp) / "runner.sock"
            socket_path.mkdir()
            self.assertEqual(
                lifecycle.socket_mount_problem(socket_path),
                "est un répertoire (piège du bind-mount Docker)")

    def test_fichier_simple(self):
        with tempfile.TemporaryDirectory() as tmp:
            socket_path = Path(tmp) / "runner.sock"
            socket_path.write_text("")
            self.assertEqual(
                lifecycle.socket_mount_problem(socket_path),
                "n'est pas un socket")

    def test_chemin_absent(self):
        self.assertEqual(
            lifecycle.socket_mount_problem(Path("/inexistant/runner.sock")),
            "n'existe pas")


class DockerGidTest(unittest.TestCase):
    def test_gid_du_socket(self):
        """Le GID du socket doit être celui du fichier réel (groupe d'accès)."""
        with tempfile.TemporaryDirectory() as tmp:
            socket_path = Path(tmp) / "docker.sock"
            socket_path.write_text("")
            self.assertEqual(
                lifecycle._docker_gid(socket_path),
                str(socket_path.stat().st_gid),
            )

    def test_socket_absent(self):
        self.assertIsNone(lifecycle._docker_gid(Path("/inexistant/docker.sock")))


class ContainerCommandTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(os.environ.pop, "OPENCODE_TOOLS_MOUNTS", None)
        os.environ.pop("OPENCODE_TOOLS_MOUNTS", None)
        self.inst = make_instance(Path("/home/alice/projet"), port=4096)
        self.home = Path("/home/alice")

    def test_nom_conteneur(self):
        self.assertEqual(
            lifecycle.runner_container_name(self.inst.instance_id),
            f"opencode-runner-{self.inst.instance_id}",
        )

    def test_commande_conteneur(self):
        cmd = lifecycle._container_start_command(self.inst, self.home, "988")

        self.assertEqual(cmd[:4], ["docker", "run", "-d", "--name"])
        self.assertIn(f"opencode-runner-{self.inst.instance_id}", cmd)
        self.assertIn(f"{os.getuid()}:{os.getgid()}", cmd)
        # Groupe du socket Docker : sans lui, "permission denied" en
        # --user uid:gid (l'appartenance hôte ne se transmet pas).
        self.assertIn("--group-add", cmd)
        self.assertEqual(cmd[cmd.index("--group-add") + 1], "988")
        self.assertIn("--network", cmd)
        # Session graphique : variables transmises pour l'interpolation
        # Compose de la stack OpenCode (DISPLAY, XAUTHORITY).
        self.assertIn("DISPLAY", cmd)
        self.assertIn("XAUTHORITY", cmd)

        # Parité des chemins : chaque racine est montée à l'identique.
        for src in (REPO_ROOT, self.inst.project_dir, self.home):
            self.assertIn(f"{src}:{src}", cmd)
        self.assertIn("/var/run/docker.sock:/var/run/docker.sock", cmd)
        self.assertIn(f"HOME={self.home}", cmd)

        # Fin de commande : image, puis socket_server.py avec le socket
        # de l'instance (le même que monte le fragment Compose du module).
        self.assertEqual(cmd[-4], OUTILLAGE_IMAGE)
        self.assertEqual(cmd[-3], "python3")
        self.assertEqual(cmd[-2], str(RUNNER_SRC_DIR / "socket_server.py"))
        self.assertEqual(cmd[-1], str(self.inst.runner_socket))

    def test_mounts_additionnels(self):
        os.environ["OPENCODE_TOOLS_MOUNTS"] = "-v /data:/data"
        cmd = lifecycle._container_start_command(self.inst, self.home, "988")
        index = cmd.index("/data:/data")
        self.assertEqual(cmd[index - 1], "-v")

    def test_sans_groupe_si_socket_inconnu(self):
        cmd = lifecycle._container_start_command(self.inst, self.home, None)
        self.assertNotIn("--group-add", cmd)


class RunnerRunningTest(unittest.TestCase):
    """État du runner : le conteneur du relais, via `docker inspect`."""

    def test_conteneur_en_marche(self):
        with mock.patch.object(lifecycle, "_container_running", return_value=True):
            self.assertTrue(lifecycle.runner_running("opencode-runner-x"))

    def test_aucun_conteneur(self):
        with mock.patch.object(lifecycle, "_container_running", return_value=False):
            self.assertFalse(lifecycle.runner_running("opencode-runner-x"))


class ExtraMountsTest(unittest.TestCase):
    """Montages additionnels OPENCODE_TOOLS_MOUNTS (liste d'arguments `-v`)."""

    def setUp(self):
        self.addCleanup(os.environ.pop, "OPENCODE_TOOLS_MOUNTS", None)
        os.environ.pop("OPENCODE_TOOLS_MOUNTS", None)

    def test_vide_par_defaut(self):
        self.assertEqual(lifecycle.extra_mounts(), [])

    def test_liste_arguments(self):
        os.environ["OPENCODE_TOOLS_MOUNTS"] = "-v /a:/a  -v /b:/b"
        self.assertEqual(lifecycle.extra_mounts(), ["-v", "/a:/a", "-v", "/b:/b"])


class HostRelayTest(unittest.TestCase):
    """Le second relais par instance (host-runner) et sa tuyauterie."""

    def setUp(self):
        self.addCleanup(os.environ.pop, "OPENCODE_TOOLS_MOUNTS", None)
        os.environ.pop("OPENCODE_TOOLS_MOUNTS", None)
        self.inst = make_instance(Path("/home/alice/projet"), port=4096)

    def test_nom_conteneur(self):
        self.assertEqual(
            lifecycle.host_runner_container_name(self.inst.instance_id),
            f"opencode-host-runner-{self.inst.instance_id}",
        )

    def test_relay_command(self):
        """Le relais partagé reçoit le chemin du serveur MCP (project = défaut)."""
        project = lifecycle.project_relay(self.inst)
        self.assertEqual(
            project.relay_command,
            [str(lifecycle.RELAY_SCRIPT), str(self.inst.runner_socket)],
        )
        host = lifecycle.host_relay(self.inst)
        self.assertEqual(
            host.relay_command,
            [
                str(lifecycle.RELAY_SCRIPT),
                str(self.inst.host_runner_socket),
                str(Path(__file__).resolve().parents[2] / "host-runner" / "src" / "server.py"),
            ],
        )

    def test_commande_conteneur_host_runner(self):
        host = lifecycle.host_relay(self.inst)
        cmd = lifecycle._container_start_command(
            self.inst, Path("/home/alice"), "988", host
        )
        self.assertIn(f"opencode-host-runner-{self.inst.instance_id}", cmd)
        self.assertEqual(cmd[-3], str(lifecycle.RELAY_SCRIPT))
        self.assertEqual(cmd[-2], str(self.inst.host_runner_socket))
        self.assertEqual(cmd[-1], host.relay_command[-1])


class WaitSocketTest(unittest.TestCase):
    """L'attente du socket n'accepte qu'un VRAI socket.

    `exists()` suffisait : un répertoire (piège du bind-mount) passait le
    test et « disponible » était annoncé alors que le montage échouerait
    plus loin.
    """

    @staticmethod
    def _relay(socket_path: Path) -> lifecycle.Relay:
        return lifecycle.Relay(
            socket=socket_path,
            log_file=socket_path.with_name("runner.log"),
            mcp_server=None,
            container_name="opencode-runner-test",
            label="runner MCP",
        )

    def test_vrai_socket(self):
        with tempfile.TemporaryDirectory() as tmp:
            socket_path = Path(tmp) / "runner.sock"
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.addCleanup(server.close)
            server.bind(str(socket_path))
            self.assertTrue(lifecycle._wait_socket(self._relay(socket_path)))

    def test_repertoire_non_accepte(self):
        with tempfile.TemporaryDirectory() as tmp:
            socket_path = Path(tmp) / "runner.sock"
            socket_path.mkdir()
            with mock.patch.object(lifecycle, "SOCKET_WAIT_ATTEMPTS", 2), \
                    mock.patch.object(lifecycle, "SOCKET_WAIT_DELAY", 0):
                self.assertFalse(lifecycle._wait_socket(self._relay(socket_path)))

    def test_chemin_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            socket_path = Path(tmp) / "runner.sock"
            with mock.patch.object(lifecycle, "SOCKET_WAIT_ATTEMPTS", 2), \
                    mock.patch.object(lifecycle, "SOCKET_WAIT_DELAY", 0):
                self.assertFalse(lifecycle._wait_socket(self._relay(socket_path)))


class StartRelayHealTest(unittest.TestCase):
    """Auto-réparation : un relais « déjà démarré » sans socket est relancé.

    Non-régression (2026-12-26, instance test-c6bdf2) : les deux relais
    tournaient (« déjà démarré ») mais leurs sockets avaient disparu —
    nettoyage des répertoires root-owned du piège du bind-mount. Or
    `socket_server.py` ne recrée jamais son socket après le démarrage : le
    fichier effacé derrière lui ne renaît pas, et `start` échouait au
    garde-fou de montage en imposant un stop/start manuel. Le relais périmé
    doit être relancé tout seul, le socket renaissant au bind.
    """

    def setUp(self):
        self.inst = make_instance(Path("/home/alice/projet"), port=4096)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.socket_path = Path(tmp.name) / "runner.sock"
        self.relay = lifecycle.Relay(
            socket=self.socket_path,
            log_file=Path(tmp.name) / "runner.log",
            mcp_server=None,
            container_name="opencode-runner-test",
            label="runner MCP",
        )

    def _start(self, running: bool):
        """Appelle `_start_relay` avec docker et l'attente de socket muets."""
        with mock.patch.object(lifecycle, "runner_running", return_value=running), \
                mock.patch.object(lifecycle, "_docker_gid", return_value="988"), \
                mock.patch.object(lifecycle, "_wait_socket", return_value=True) as wait, \
                mock.patch.object(
                    lifecycle.subprocess, "run",
                    return_value=mock.Mock(returncode=0, stdout="", stderr=""),
                ) as run:
            result = lifecycle._start_relay(self.inst, self.relay)
        return result, run, wait

    def test_deja_demarre_socket_sain(self):
        """Relais en marche et socket sain : rien à faire, aucun appel docker."""
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(server.close)
        server.bind(str(self.socket_path))

        result, run, wait = self._start(running=True)

        # Rien n'a été (re)démarré : le socket est resté le même.
        self.assertEqual(result, lifecycle.RelayStart(True, False))
        run.assert_not_called()
        wait.assert_not_called()

    def test_en_marche_sans_socket_redemarre(self):
        """Socket absent derrière un relais en marche : relais relancé."""
        result, run, wait = self._start(running=True)

        self.assertEqual(result, lifecycle.RelayStart(True, True))
        self.assertEqual(run.call_args_list[0].args[0][:3], ["docker", "rm", "-f"])
        self.assertEqual(run.call_args_list[1].args[0][:2], ["docker", "run"])
        wait.assert_called_once()

    def test_en_marche_socket_repertoire(self):
        """Piège du bind-mount : le répertoire est nettoyé, le relais relancé."""
        self.socket_path.mkdir()
        (self.socket_path / "interieur").write_text("x")

        result, run, wait = self._start(running=True)

        self.assertEqual(result, lifecycle.RelayStart(True, True))
        self.assertFalse(self.socket_path.exists())
        self.assertEqual(run.call_args_list[1].args[0][:2], ["docker", "run"])

    def test_conteneur_arrete_socket_orphelin(self):
        """Conteneur arrêté avec socket orphelin : nettoyé puis démarré."""
        self.socket_path.write_text("")

        result, run, wait = self._start(running=False)

        self.assertEqual(result, lifecycle.RelayStart(True, True))
        self.assertFalse(self.socket_path.exists())
        self.assertEqual(run.call_args_list[1].args[0][:2], ["docker", "run"])


if __name__ == "__main__":
    unittest.main()
