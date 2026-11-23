"""Tests de tools/runner/lifecycle.py (backends hôte et container)."""

import os
import subprocess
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
    """État du runner sur ses deux backends (hôte par pid, container par docker)."""

    def _pid_file(self, tmp: str, content: str | None) -> Path:
        pid_file = Path(tmp) / "project-runner.pid"
        if content is not None:
            pid_file.write_text(content, encoding="utf-8")
        return pid_file

    def test_pid_vivant(self):
        """Backend hôte : le pid du fichier suffit (celui du test, vivant)."""
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = self._pid_file(tmp, f"{os.getpid()}\n")
            with mock.patch.object(lifecycle, "_container_running", return_value=False):
                self.assertTrue(lifecycle.runner_running(pid_file, "opencode-runner-x"))

    def test_pid_perime_tombe_sur_le_conteneur(self):
        """Un pid mort ou illisible ne compte pas : seul le conteneur décide."""
        process = subprocess.Popen([sys.executable, "-c", "pass"])
        process.wait()  # pid récolté : os.kill lèvera ProcessLookupError
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = self._pid_file(tmp, f"{process.pid}\n")
            with mock.patch.object(lifecycle, "_container_running", return_value=True):
                self.assertTrue(lifecycle.runner_running(pid_file, "opencode-runner-x"))
            with mock.patch.object(lifecycle, "_container_running", return_value=False):
                self.assertFalse(lifecycle.runner_running(pid_file, "opencode-runner-x"))

    def test_conteneur_sans_pid(self):
        """Non-régression : le backend container n'écrit pas de pid file.

        `list` jugeait le runner sur le seul pid file : en mode container il
        n'y en a pas, et « ARRÊTÉ » s'affichait pour un runner vivant
        (constaté sur refonte-stgs, dont le socket acceptait les connexions).
        """
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = self._pid_file(tmp, None)
            with mock.patch.object(lifecycle, "_container_running", return_value=True):
                self.assertTrue(lifecycle.runner_running(pid_file, "opencode-runner-x"))

    def test_aucun_backend(self):
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = self._pid_file(tmp, None)
            with mock.patch.object(lifecycle, "_container_running", return_value=False):
                self.assertFalse(lifecycle.runner_running(pid_file, "opencode-runner-x"))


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


if __name__ == "__main__":
    unittest.main()
