"""Tests de host-runner/src/hostrun.py (construction d'argv, exécution).

Ce que ces tests protègent : l'agent ne peut PAS faire exécuter autre
chose que ce que l'alias prévoit — chaque valeur devient un seul
élément d'argv (jamais re-tokenisée), l'exécution se fait sans shell,
et les paramètres réservés (`{project}`) ne viennent que du serveur.
"""

import io
import os
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "host-runner" / "src"))

import catalog  # noqa: E402
import hostrun  # noqa: E402


class BuildArgvTest(unittest.TestCase):
    """Formes d'alias testées via des fixtures locales.

    Les alias embarqués du socle sont réduits (list, git.push, web.open) ;
    les formes vérifiées ici (paramètre optionnel omis, expansion de flag,
    paramètre réservé) sont celles de n'importe quel alias de catalogue —
    elles sont donc construites ici, sans dépendre du contenu de builtin.
    """

    def setUp(self):
        self.add = catalog.build_alias(
            "test.add",
            {
                "description": "d",
                "argv": ["/bin/echo", "{project}", "{branch}", "{dir}", "{base}"],
                "params": {
                    "project": {"description": "p", "required": True, "pattern": "^/.*"},
                    "branch": {"description": "b", "required": True,
                               "pattern": "^[A-Za-z0-9._][A-Za-z0-9._/-]*$"},
                    "dir": {"description": "d", "required": False,
                            "pattern": "^[A-Za-z0-9._-]+$"},
                    "base": {"description": "p", "required": False,
                             "pattern": "^[A-Za-z0-9._][A-Za-z0-9._/-]*$",
                             "flag": "--base"},
                },
            },
            internal=("project",),
            check_binary=False,
        )
        self.release = catalog.build_alias(
            "test.release",
            {
                "description": "d",
                "argv": ["/bin/echo", "{project}", "{token}"],
                "params": {
                    "project": {"description": "p", "required": True, "pattern": "^/.*"},
                    "token": {"description": "t", "required": True,
                              "pattern": "^[0-9a-f]{32}$", "flag": "--token"},
                },
            },
            internal=("project",),
            check_binary=False,
        )
        self.internal = {"project": "/home/p/projet"}

    def test_arguments_fixes_et_valeur_unique(self):
        """La valeur reste UN élément d'argv, même avec des espaces."""
        alias = catalog.parse_catalog(
            'version: 1\ncommands:\n  x:\n    description: d\n'
            '    argv: ["echo", "{v}"]\n    params:\n      v:\n        pattern: "^.*$"\n'
        )["x"]
        argv = hostrun.build_argv(alias, {"v": "un deux; trois"})
        self.assertEqual(argv, ["echo", "un deux; trois"])

    def test_parametres_inconnus_refuses(self):
        with self.assertRaises(hostrun.HostRunError):
            hostrun.build_argv(self.add, {"branch": "b", "inconnu": "1"}, self.internal)

    def test_parametre_reserve_refuse(self):
        """L'agent ne peut pas fournir `{project}` — c'est le serveur qui le remplit."""
        with self.assertRaises(hostrun.HostRunError):
            hostrun.build_argv(self.add, {"branch": "b", "project": "/evil"}, self.internal)

    def test_parametre_reserve_interne(self):
        with self.assertRaises(hostrun.HostRunError):
            hostrun.build_argv(self.add, {"branch": "b"})
        argv = hostrun.build_argv(self.add, {"branch": "b"}, self.internal)
        self.assertIn("/home/p/projet", argv)

    def test_obligatoire_manquant(self):
        with self.assertRaises(hostrun.HostRunError):
            hostrun.build_argv(self.add, {}, self.internal)

    def test_enum_valide(self):
        alias = catalog.parse_catalog(
            'version: 1\ncommands:\n  x:\n    description: d\n'
            '    argv: ["echo", "{s}"]\n    params:\n      s:\n        enum: [a, b]\n'
        )["x"]
        self.assertEqual(hostrun.build_argv(alias, {"s": "a"}), ["echo", "a"])
        with self.assertRaises(hostrun.HostRunError):
            hostrun.build_argv(alias, {"s": "c"})

    def test_pattern_ancrage_fullmatch(self):
        """La regexp est ancrée : une correspondance partielle ne passe pas."""
        alias = catalog.parse_catalog(
            'version: 1\ncommands:\n  x:\n    description: d\n'
            '    argv: ["echo", "{n}"]\n    params:\n      n:\n        pattern: "^[0-9]+$"\n'
        )["x"]
        self.assertEqual(hostrun.build_argv(alias, {"n": "12"}), ["echo", "12"])
        with self.assertRaises(hostrun.HostRunError):
            hostrun.build_argv(alias, {"n": "12; rm -rf /"})

    def test_default_applique(self):
        alias = catalog.parse_catalog(
            'version: 1\ncommands:\n  x:\n    description: d\n'
            '    argv: ["echo", "{n}"]\n    params:\n      n:\n'
            '        pattern: "^[0-9]+$"\n        default: "100"\n'
        )["x"]
        self.assertEqual(hostrun.build_argv(alias, {}), ["echo", "100"])

    def test_optionnel_omis(self):
        """Un paramètre optionnel sans valeur disparaît de l'argv (et son option)."""
        argv = hostrun.build_argv(self.add, {"branch": "b"}, self.internal)
        self.assertEqual(argv[-2:], ["/home/p/projet", "b"])
        self.assertNotIn("--base", argv)
        argv = hostrun.build_argv(
            self.add, {"branch": "b", "base": "main"}, self.internal
        )
        self.assertIn("--base", argv)
        self.assertEqual(argv[argv.index("--base") + 1], "main")

    def test_flag_expansion(self):
        argv = hostrun.build_argv(
            self.release, {"token": "a" * 32}, self.internal
        )
        self.assertEqual(argv[argv.index("--token") + 1], "a" * 32)
        with self.assertRaises(hostrun.HostRunError):
            hostrun.build_argv(self.release, {"token": "zz"}, self.internal)


class RunAliasTest(unittest.TestCase):
    def setUp(self):
        self.alias = catalog.parse_catalog(
            'version: 1\ncommands:\n  x:\n    description: d\n'
            '    argv: ["echo", "ok"]\n'
        )["x"]

    def test_execution_sans_shell(self):
        """Non-régression : l'exécution passe par argv, jamais par une chaîne shell."""
        with mock.patch.object(
            hostrun.subprocess, "run",
            return_value=mock.Mock(returncode=0, stdout="bonjour", stderr=""),
        ) as run:
            result = hostrun.run_alias(self.alias, {}, ".")

        self.assertEqual(result, "bonjour")
        args, kwargs = run.call_args
        self.assertEqual(args[0], ["echo", "ok"])
        self.assertNotIn("shell", kwargs)

    def test_audit_sur_stderr(self):
        """Chaque exécution est journalisée (alias, paramètres, code de sortie)."""
        stderr = io.StringIO()
        with mock.patch.object(
            hostrun.subprocess, "run",
            return_value=mock.Mock(returncode=0, stdout="", stderr=""),
        ):
            with redirect_stderr(stderr):
                hostrun.run_alias(self.alias, {}, ".")
        self.assertIn("host-run", stderr.getvalue())
        self.assertIn("alias=x", stderr.getvalue())
        self.assertIn("exit=0", stderr.getvalue())

    def test_echec_rapporte(self):
        with mock.patch.object(
            hostrun.subprocess, "run",
            return_value=mock.Mock(returncode=3, stdout="", stderr="raté"),
        ):
            result = hostrun.run_alias(self.alias, {}, ".")
        self.assertIn("code 3", result)
        self.assertIn("raté", result)

    def test_expiration(self):
        import subprocess as sp

        with mock.patch.object(
            hostrun.subprocess, "run", side_effect=sp.TimeoutExpired(cmd="x", timeout=1)
        ):
            with self.assertRaises(hostrun.HostRunError):
                hostrun.run_alias(self.alias, {}, ".")

    def test_binaire_introuvable(self):
        with mock.patch.object(
            hostrun.subprocess, "run", side_effect=FileNotFoundError
        ):
            with self.assertRaises(hostrun.HostRunError):
                hostrun.run_alias(self.alias, {}, ".")


if __name__ == "__main__":
    unittest.main()
