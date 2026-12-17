"""Tests de tools/compose/client.py (frontière Docker).

Notamment `exec_opencode_stream` : la sortie doit être affichée au fil de
l'eau ET capturée — c'est ce qui permet à `boilersuit pair` de relire le
lien d'appairage pour proposer de l'ouvrir, sans perdre l'affichage live.
"""

import io
import re
import sys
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


class ImageOfficielleTest(unittest.TestCase):
    """Le binaire OpenCode vient de l'image officielle, sans build sur mesure.

    Non-régression : le socle ne construit plus d'artefact patché
    (`Dockerfile.opencode` a été retiré) et **prend l'image officielle
    comme base** — la copier dans une autre distribution échouait au
    lancement (binaire musl d'Alpine sur Debian glibc : « not found »).
    Deux contrats à tenir : le registre officiel avec un tag 2.x nommé
    explicitement (le tag `latest` du registre reste sur OpenCode 1), et
    la commande du conteneur qui ne doit PAS répéter `opencode` —
    l'ENTRYPOINT de l'image officielle l'est déjà.
    """

    def test_dockerfile_reference_le_registre_officiel(self):
        dockerfile = (Path(__file__).resolve().parents[2] / "Dockerfile").read_text()
        self.assertIn("FROM ghcr.io/anomalyco/opencode:${OPENCODE_VERSION}", dockerfile)
        self.assertNotIn("opencode-patched", dockerfile)

    def test_version_explicite(self):
        dockerfile = (Path(__file__).resolve().parents[2] / "Dockerfile").read_text()
        version = re.search(r"^ARG OPENCODE_VERSION=(\S+)", dockerfile, re.MULTILINE).group(1)
        self.assertRegex(version, r"^2\.\d+\.\d+$")

    def test_commande_sans_double_entrypoint(self):
        # ENTRYPOINT = `opencode` (image officielle) : `command:` ne porte
        # que les arguments, sinon le conteneur reçoit
        # `opencode opencode serve …` et redémarre en boucle.
        compose = (Path(__file__).resolve().parents[2] / "compose.yaml").read_text()
        block = re.search(r"command:\n((?:\s+- .+\n)+)", compose).group(1)
        first = block.strip().splitlines()[0].strip()
        self.assertEqual(first, "- serve")


if __name__ == "__main__":
    unittest.main()
