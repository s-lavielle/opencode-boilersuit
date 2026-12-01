"""Tests de tools/cli/commands/gitpush.py (publication de branche).

Pourquoi : `git-push` est la voie de livraison des sessions — son argv
est fixe (`git -C <projet> push <remote> <branche>`) et ne transporte
jamais de paramètre libre vers le relais hôte. Ces tests verrouillent la
construction de l'argv (validation des composants), la voie directe
(mode classique : exécution sur l'hôte) et la voie relayée (mode
container : outil hostrelay, exécution relocalisée sur l'hôte car l'image
d'outillage n'a pas d'identité SSH).
"""

import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hostrelay  # noqa: E402
from cli.commands import gitpush  # noqa: E402
from common.errors import CommandError  # noqa: E402

ROOT = Path("/projet/enregistre")


class BuildArgvTest(unittest.TestCase):
    def test_argv_fixe(self):
        self.assertEqual(
            gitpush.build_argv(ROOT, "v1/275-fix", "origin"),
            ["git", "-C", str(ROOT), "push", "origin", "v1/275-fix"],
        )

    def test_composants_inexploitables_refuses(self):
        """Ni métacaractère shell, ni option, ni vide : le relais ne reçoit que du validé."""
        for branche in ("", "-oProxyCommand=evil", "a b", "a\nb", "a;rm -rf /"):
            with self.assertRaises(CommandError):
                gitpush.build_argv(ROOT, branche, "origin")
        for remote in ("", "a b", "https://x/y", "-x"):
            with self.assertRaises(CommandError):
                gitpush.build_argv(ROOT, "v1/1-fix", remote)


class CmdGitpushTest(unittest.TestCase):
    def test_mode_classique_execute_sur_l_hote(self):
        with mock.patch.object(gitpush.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, stdout="ok\n", stderr="")
            with mock.patch.object(gitpush, "runtime_mode", return_value="host"):
                with mock.patch("builtins.print"):
                    code = gitpush.cmd_gitpush(ROOT, ["v1/1-fix"])

        self.assertEqual(code, 0)
        run.assert_called_once()
        argv = run.call_args.args[0]
        self.assertEqual(argv, ["git", "-C", str(ROOT), "push", "origin", "v1/1-fix"])

    def test_mode_container_relaie_vers_le_demon(self):
        """L'image d'outillage n'a pas d'identité SSH : le push part de l'hôte."""
        with mock.patch.object(gitpush, "runtime_mode", return_value="container"):
            with mock.patch.object(hostrelay, "request") as relay:
                relay.return_value = (True, "push ok")
                with mock.patch("builtins.print"):
                    code = gitpush.cmd_gitpush(ROOT, ["v1/1-fix", "upstream"])

        self.assertEqual(code, 0)
        relay.assert_called_once()
        argv, timeout = relay.call_args.args[0], relay.call_args.kwargs["timeout"]
        self.assertEqual(argv, ["git", "-C", str(ROOT), "push", "upstream", "v1/1-fix"])
        self.assertEqual(timeout, gitpush.PUSH_TIMEOUT)

    def test_echec_remonte_avec_sa_cause(self):
        result = subprocess.CompletedProcess([], 128, stdout="", stderr="fatal: refused")
        with mock.patch.object(gitpush, "runtime_mode", return_value="host"):
            with mock.patch.object(gitpush.subprocess, "run", return_value=result):
                with self.assertRaises(CommandError) as ctx:
                    gitpush.cmd_gitpush(ROOT, ["v1/1-fix"])

        self.assertIn("128", str(ctx.exception))
        self.assertIn("fatal: refused", str(ctx.exception))

    def test_arguments_invalides(self):
        with self.assertRaises(CommandError):
            gitpush.cmd_gitpush(ROOT, [])
        with self.assertRaises(CommandError):
            gitpush.cmd_gitpush(ROOT, ["a", "b", "c"])


if __name__ == "__main__":
    unittest.main()
