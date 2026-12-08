"""Tests de tools/compose/client.py (frontière Docker).

Notamment `exec_opencode_stream` : la sortie doit être affichée au fil de
l'eau ET capturée — c'est ce qui permet à `boilersuit pair` de relire le
lien d'appairage pour proposer de l'ouvrir, sans perdre l'affichage live.
"""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.paths import SERVICE  # noqa: E402
import compose.client as compose_client  # noqa: E402


class FakeStdout:
    """Sortie de Popen simulée : chunks servis un par un (fin = b"")."""

    def __init__(self, chunks):
        self._chunks = list(chunks)

    def read1(self, _size):
        return self._chunks.pop(0) if self._chunks else b""


class FakeProc:
    def __init__(self, chunks, code=0):
        self.stdout = FakeStdout(chunks)
        self._code = code

    def wait(self):
        return self._code


class ExecOpencodeStreamTest(unittest.TestCase):
    def _compose(self):
        return compose_client.Compose(
            env_file=Path("/tmp/env"), project_name="p", files=[]
        )

    def test_sortie_affichee_et_capturée(self):
        chunks = [b"lien :\r\n", b"http://127.0.0.1:1234/auth/connect/tok\r\n"]
        captured = {}

        def fake_popen(command, **kwargs):
            captured["command"] = command
            return FakeProc(chunks)

        out = io.StringIO()
        with mock.patch.object(compose_client.subprocess, "Popen", side_effect=fake_popen):
            with redirect_stdout(out):
                code, output = self._compose().exec_opencode_stream("pair", tty=True)

        self.assertEqual(code, 0)
        # Affichée au fil de l'eau, puis relue à l'identique.
        self.assertEqual(out.getvalue(), "".join(c.decode() for c in chunks))
        self.assertEqual(output, out.getvalue())
        self.assertEqual(
            captured["command"][-4:],
            ["exec", SERVICE, "opencode", "pair"],
        )

    def test_sans_tty_passe_exec_T(self):
        captured = {}

        def fake_popen(command, **kwargs):
            captured["command"] = command
            return FakeProc([b"x"])

        with mock.patch.object(compose_client.subprocess, "Popen", side_effect=fake_popen):
            with redirect_stdout(io.StringIO()):
                self._compose().exec_opencode_stream("pair")

        self.assertEqual(captured["command"][-5:], ["exec", "-T", SERVICE, "opencode", "pair"])

    def test_caractere_utf8_coupe_entre_deux_chunks(self):
        """Un chunk peut couper un caractère multioctet : le décodage est incrémental."""
        payload = "éà".encode()
        chunks = [payload[:1], payload[1:2], payload[2:] + b"\n"]

        with mock.patch.object(
            compose_client.subprocess, "Popen", side_effect=lambda *a, **k: FakeProc(chunks)
        ):
            with redirect_stdout(io.StringIO()):
                _, output = self._compose().exec_opencode_stream("pair")

        self.assertEqual(output, "éà\n")

    def test_code_de_retour_transmis(self):
        with mock.patch.object(
            compose_client.subprocess, "Popen", side_effect=lambda *a, **k: FakeProc([b"e"], code=2)
        ):
            with redirect_stdout(io.StringIO()):
                code, _ = self._compose().exec_opencode_stream("pair")

        self.assertEqual(code, 2)

    def test_docker_absent_rend_127(self):
        """OSError (docker introuvable) : code 127, jamais une exception."""
        with mock.patch.object(
            compose_client.subprocess, "Popen", side_effect=OSError("no docker")
        ):
            with redirect_stdout(io.StringIO()):
                code, output = self._compose().exec_opencode_stream("pair")

        self.assertEqual(code, 127)
        self.assertIn("no docker", output)


class OpencodeArtifactName(unittest.TestCase):
    """Artefact du binaire OpenCode : la version vient du Dockerfile du projet.

    Source unique : le défaut `ARG OPENCODE_VERSION` alimente la ligne
    `FROM opencode-patched:<version>` — c'est ce nom que `boilersuit build`
    doit retrouver dans le daemon avant de lancer compose.
    """

    def _name(self, dockerfile: str):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Dockerfile").write_text(dockerfile)
            with mock.patch.object(compose_client, "REPO_ROOT", root):
                return compose_client.opencode_artifact_name()

    def test_lit_le_defaut_arg(self):
        # L'ARG n'est pas en première ligne : la lecture doit être multiline.
        name = self._name("FROM oven/bun\nARG OPENCODE_VERSION=9.9.9\nFROM opencode-patched:${OPENCODE_VERSION} AS x\n")
        self.assertEqual(name, "opencode-patched:9.9.9")

    def test_sans_arg(self):
        self.assertIsNone(self._name("FROM debian:bookworm-slim\n"))

    def test_dockerfile_reel_reference_artefact(self):
        # Le Dockerfile du projet référence bien l'artefact : le garde-fou
        # de `boilersuit build` y trouve son nom.
        name = compose_client.opencode_artifact_name()
        self.assertIsNotNone(name)
        self.assertTrue(name.startswith("opencode-patched:"))

    def test_absent_du_daemon(self):
        with mock.patch.object(compose_client, "opencode_artifact_name", return_value="opencode-patched:9.9.9"):
            with mock.patch.object(compose_client.subprocess, "run") as run:
                run.return_value.returncode = 1
                self.assertEqual(compose_client.missing_opencode_artifact(), "opencode-patched:9.9.9")
                run.return_value.returncode = 0
                self.assertIsNone(compose_client.missing_opencode_artifact())


if __name__ == "__main__":
    unittest.main()
