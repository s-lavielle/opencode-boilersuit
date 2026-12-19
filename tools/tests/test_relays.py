"""Tests des canaux de relais (host-runner/relays/) et de leur routage.

Pourquoi : `git.push` est la voie de livraison des sessions — son argv est
fixe (`git -C <projet> push <remote> <branche>`) et ne transporte jamais de
paramètre libre vers le relais hôte. Ces tests verrouillent la forme
exigée par chaque canal, la voie directe (mode classique : exécution sur
l'hôte) et la voie relayée (mode container : outil hostrelay, exécution
relocalisée sur l'hôte car l'image d'outillage n'a pas d'identité SSH),
ainsi que le routage de hostrun.run_alias. Les commandes `open-url` et
`git-push` n'existent plus comme commandes du CLI : elles vivent dans les
catalogues de commandes du host-runner (test_host_sources).
"""

import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "host-runner" / "src"))

import hostrelay  # noqa: E402
import urlrelay  # noqa: E402
from catalog import load_relay, parse_catalog  # noqa: E402
from cli import parser as cli_parser  # noqa: E402
from hostrun import run_alias  # noqa: E402

ROOT = Path("/projet/enregistre")

GIT_PUSH = """
version: 1
commands:
  git.push:
    description: "Publie une branche"
    relay: host
    argv: ["git", "-C", "{project}", "push", "{remote}", "{branche}"]
    timeout: 300
    params:
      project:
        internal: true
        pattern: '^/.*'
      branche:
        pattern: '^[A-Za-z0-9._][A-Za-z0-9._/-]*$'
      remote:
        pattern: '^[A-Za-z0-9._][A-Za-z0-9._-]*$'
        default: origin
"""


class CanalHostTest(unittest.TestCase):
    """Canal `host` : argv exécuté sur l'hôte, jamais de placeholder en tête."""

    def setUp(self):
        self.relay = load_relay("host")

    def test_check_argv(self):
        self.relay.check_argv(["git", "-C", "/p", "push", "origin", "b"])
        with self.assertRaises(ValueError):
            self.relay.check_argv([])
        with self.assertRaises(ValueError):
            self.relay.check_argv(["{project}", "push"])

    def test_mode_classique_execute_sur_l_hote(self):
        with mock.patch.object(self.relay.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, stdout="ok\n", stderr="")
            with mock.patch.object(self.relay, "runtime_mode", return_value="host"):
                ok, detail = self.relay.request(["git", "push", "origin", "b"], 30)

        self.assertTrue(ok)
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0], ["git", "push", "origin", "b"])

    def test_mode_container_relaie_vers_le_demon(self):
        """L'image d'outillage n'a pas d'identité SSH : le push part de l'hôte."""
        with mock.patch.object(self.relay, "runtime_mode", return_value="container"):
            with mock.patch.object(hostrelay, "request") as relay:
                relay.return_value = (True, "push ok")
                ok, detail = self.relay.request(["git", "push", "origin", "b"], 300)

        self.assertTrue(ok)
        relay.assert_called_once()
        self.assertEqual(relay.call_args.args[0], ["git", "push", "origin", "b"])
        self.assertEqual(relay.call_args.kwargs["timeout"], 300)

    def test_echec_remonte_avec_sa_cause(self):
        result = subprocess.CompletedProcess([], 128, stdout="", stderr="fatal: refused")
        with mock.patch.object(self.relay, "runtime_mode", return_value="host"):
            with mock.patch.object(self.relay.subprocess, "run", return_value=result):
                ok, detail = self.relay.request(["git", "push", "origin", "b"], 30)

        self.assertFalse(ok)
        self.assertIn("128", detail)
        self.assertIn("fatal: refused", detail)


class CanalUrlTest(unittest.TestCase):
    """Canal `url` : une URL venue d'un paramètre validé, rien d'autre."""

    def setUp(self):
        self.relay = load_relay("url")

    def test_check_argv(self):
        self.relay.check_argv(["{url}"])
        for refused in (["https://x.test"], ["{url}", "deux"], [], ["{URL}"]):
            with self.assertRaises(ValueError):
                self.relay.check_argv(refused)

    def test_ouvre_l_url(self):
        with mock.patch.object(urlrelay, "open_url", return_value=(True, "navigateur")):
            ok, detail = self.relay.request(["https://x.test/a"], 60)

        self.assertTrue(ok)
        self.assertEqual(detail, "navigateur")


class RoutageTest(unittest.TestCase):
    """hostrun.run_alias route les alias `relay:` vers leur canal."""

    def _alias(self):
        return parse_catalog(GIT_PUSH)["git.push"]

    def test_execute_via_le_canal(self):
        alias = self._alias()

        with mock.patch.object(hostrelay, "request", return_value=(True, "push ok")) as relay:
            with mock.patch("common.runtime.runtime_mode", return_value="container"):
                output = run_alias(
                    alias,
                    {"branche": "v1/1-fix"},
                    ROOT,
                    {"project": str(ROOT)},
                )

        self.assertEqual(output, "push ok")
        argv, timeout = relay.call_args.args[0], relay.call_args.kwargs["timeout"]
        self.assertEqual(argv, ["git", "-C", str(ROOT), "push", "origin", "v1/1-fix"])
        self.assertEqual(timeout, 300)

    def test_echec_du_canal_remonte(self):
        alias = self._alias()

        with mock.patch.object(hostrelay, "request", return_value=(False, "refusé")):
            with mock.patch("common.runtime.runtime_mode", return_value="container"):
                output = run_alias(
                    alias,
                    {"branche": "v1/1-fix", "remote": "upstream"},
                    ROOT,
                    {"project": str(ROOT)},
                )

        self.assertIn("Commande échouée", output)
        self.assertIn("refusé", output)


class CliSansCommandesRelaisTest(unittest.TestCase):
    """open-url et git-push ne sont plus des commandes du CLI `boilersuit`.

    Elles vivent dans les catalogues du host-runner : les sortir du CLI
    évite de les exposer comme commandes utilisateur alors qu'elles ne
    servent qu'au relais (host-runner)."""

    def test_commandes_absentes_du_cli(self):
        self.assertNotIn("open-url", cli_parser.KNOWN_COMMANDS)
        self.assertNotIn("git-push", cli_parser.KNOWN_COMMANDS)


if __name__ == "__main__":
    unittest.main()
