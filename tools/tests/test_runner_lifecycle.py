"""Tests de tools/runner/lifecycle.py (backends hôte et container)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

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
            lifecycle._runner_container_name(self.inst),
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


if __name__ == "__main__":
    unittest.main()
