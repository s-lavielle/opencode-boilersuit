"""Tests de tools/cli/commands/opencode.py (passerelle CLI du conteneur).

Pourquoi : la commande relaie des arguments libres vers `opencode` dans
le conteneur du projet (passthrough assumé : `compose exec` reçoit une
liste d'arguments, sans shell). Ces tests verrouillent la transmission
exacte des arguments, le refus quand le conteneur est arrêté et la
propagation du code de retour — les trois comportements dont dépend la
confiance dans la passerelle.
"""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cli.commands import opencode as oc  # noqa: E402

ROOT = Path("/projet/enregistre")


def fake_compose(running: bool, result: tuple[int, str] = (0, "")) -> mock.Mock:
    compose = mock.Mock()
    compose.service_running.return_value = running
    compose.exec_opencode_stream.return_value = result
    return compose


class CmdOpencodeTest(unittest.TestCase):
    def _run(self, compose: mock.Mock, args: list[str]) -> int:
        with mock.patch.object(oc.shutil, "which", return_value="/usr/bin/docker"):
            with mock.patch.object(oc, "write_env", return_value=mock.Mock()):
                with mock.patch.object(oc, "compose_for", return_value=compose):
                    with mock.patch.object(oc.sys, "stdin", mock.Mock(isatty=lambda: False)):
                        with mock.patch("builtins.print"):
                            return oc.cmd_opencode(ROOT, args)

    def test_arguments_relayes_tels_quels(self):
        compose = fake_compose(True)
        code = self._run(compose, ["api", "get", "/api/plugin"])
        self.assertEqual(code, 0)
        compose.exec_opencode_stream.assert_called_once_with(
            "api", "get", "/api/plugin", tty=False
        )

    def test_conteneur_arrete_refuse(self):
        compose = fake_compose(False)
        code = self._run(compose, ["api", "get", "/api/plugin"])
        self.assertEqual(code, 1)
        compose.exec_opencode_stream.assert_not_called()

    def test_code_de_retour_propage(self):
        compose = fake_compose(True, (3, ""))
        code = self._run(compose, ["api", "get", "/api/plugin"])
        self.assertEqual(code, 3)

    def test_sans_arguments_tty_herite(self):
        """`boilersuit opencode <projet>` nu lance la CLI interactive."""
        compose = fake_compose(True)
        with mock.patch.object(oc.shutil, "which", return_value="/usr/bin/docker"):
            with mock.patch.object(oc, "write_env", return_value=mock.Mock()):
                with mock.patch.object(oc, "compose_for", return_value=compose):
                    with mock.patch.object(oc.sys, "stdin", mock.Mock(isatty=lambda: True)):
                        with mock.patch("builtins.print"):
                            code = oc.cmd_opencode(ROOT, [])
        self.assertEqual(code, 0)
        compose.exec_opencode_stream.assert_called_once_with(tty=True)

    def test_docker_absent_indique_le_conteneur(self):
        """Pas de docker : la passerelle ne sert pas — pointer vers `opencode`."""
        with mock.patch.object(oc.shutil, "which", return_value=None):
            with mock.patch.object(oc, "write_env") as write_env:
                with mock.patch("builtins.print"):
                    code = oc.cmd_opencode(ROOT, ["api", "get", "/api/info"])
        self.assertEqual(code, 127)
        write_env.assert_not_called()


if __name__ == "__main__":
    unittest.main()
