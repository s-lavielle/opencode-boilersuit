"""Tests de tools/runner/hostcall.py (client MCP du socket host-runner).

Pourquoi : ce client est la voie de repli de `boilersuit pair` pour faire
ouvrir le navigateur par l'hôte (mode container : `xdg-open` absent de
l'environnement de la CLI). Ces tests verrouillent le protocole minimal
(handshake initialize, puis tools/call) et la distinction entre exécution
réussie et refus rapporté en texte par le serveur host-runner.
"""

import json
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runner.hostcall import HostCallError, call_host_run  # noqa: E402


class FakeMcpServer:
    """Serveur MCP scripté sur socket Unix : initialize puis tools/call.

    `received` garde les appels `tools/call` reçus (pour vérifier la
    transmission des arguments) ; `silent` accepte la connexion sans jamais
    répondre (test de délai).
    """

    def __init__(self, socket_path: Path, *, text: str = "(commande terminée sans sortie)",
                 is_error: bool = False, rpc_error: bool = False, silent: bool = False):
        self.socket_path = socket_path
        self.text = text
        self.is_error = is_error
        self.rpc_error = rpc_error
        self.silent = silent
        self.received: list[dict] = []
        self._sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._sock.bind(str(socket_path))
        self._sock.listen(1)
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _reply(self, conn: socket.socket, request_id, message: dict) -> None:
        message.setdefault("jsonrpc", "2.0")
        message["id"] = request_id
        conn.sendall((json.dumps(message) + "\n").encode())

    def _serve(self) -> None:
        conn, _ = self._sock.accept()
        with conn:
            if self.silent:
                # Reste connecté sans jamais répondre : le client doit
                # expirer par lui-même (et non voir une fermeture).
                while conn.recv(65536):
                    pass
                return
            stream = conn.makefile("r", encoding="utf-8")
            for line in stream:
                message = json.loads(line)
                method = message.get("method")

                if method == "initialize":
                    self._reply(conn, message["id"], {
                        "result": {
                            "protocolVersion": "2025-06-18",
                            "capabilities": {},
                            "serverInfo": {"name": "fake", "version": "0"},
                        }
                    })
                elif method == "tools/call":
                    self.received.append(message["params"])
                    if self.rpc_error:
                        self._reply(conn, message["id"], {
                            "error": {"code": -32603, "message": "panne interne"}
                        })
                    else:
                        self._reply(conn, message["id"], {
                            "result": {
                                "content": [{"type": "text", "text": self.text}],
                                "isError": self.is_error,
                            }
                        })

    def close(self) -> None:
        self._sock.close()
        self._thread.join(timeout=2)


class CallHostRunTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.socket_path = Path(self._tmp.name) / "host-runner.sock"

    def _call(self, server: FakeMcpServer | None = None, **kwargs):
        if server is not None:
            self.addCleanup(server.close)
        return call_host_run(
            self.socket_path,
            kwargs.pop("name", "ouvrir-url"),
            kwargs.pop("project_dir", "/projet"),
            kwargs.pop("params", {"url": "http://127.0.0.1:1/x"}),
            **kwargs,
        )

    def test_appel_reussi(self):
        server = FakeMcpServer(self.socket_path)
        ok, text = self._call(server)

        self.assertTrue(ok)
        self.assertIn("terminée", text)
        # Les arguments de l'agent sont transmis tels quels au serveur.
        arguments = server.received[0]["arguments"]
        self.assertEqual(arguments["name"], "ouvrir-url")
        self.assertEqual(arguments["project_dir"], "/projet")
        self.assertEqual(arguments["params"], {"url": "http://127.0.0.1:1/x"})

    def test_echec_rapporte_en_texte(self):
        """host_run rapporte les échecs en texte : ok doit être faux."""
        server = FakeMcpServer(self.socket_path, text="Commande échouée (code 3) :\nboom")
        ok, text = self._call(server)

        self.assertFalse(ok)
        self.assertIn("boom", text)

    def test_refus_rapporte_en_texte(self):
        server = FakeMcpServer(self.socket_path, text="Refusé — paramètre url : valeur invalide")
        ok, _ = self._call(server)
        self.assertFalse(ok)

    def test_is_error_mcp(self):
        server = FakeMcpServer(self.socket_path, text="détail", is_error=True)
        ok, text = self._call(server)
        self.assertFalse(ok)
        self.assertEqual(text, "détail")

    def test_erreur_rpc(self):
        server = FakeMcpServer(self.socket_path, rpc_error=True)
        with self.assertRaises(HostCallError) as ctx:
            self._call(server)
        self.assertIn("panne interne", str(ctx.exception))

    def test_socket_absent(self):
        with self.assertRaises(HostCallError) as ctx:
            self._call()
        self.assertIn("module boilersuit/host-runner", str(ctx.exception))

    def test_sans_reponse(self):
        server = FakeMcpServer(self.socket_path, silent=True)
        with self.assertRaises(HostCallError) as ctx:
            self._call(server, timeout=0.3)
        self.assertIn("sans réponse", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
