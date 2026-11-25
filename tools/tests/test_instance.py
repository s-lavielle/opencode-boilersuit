"""Tests de tools/instance (identité, registre de ports, environnement)."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import instance.settings as settings_mod  # noqa: E402
import instance.identity as identity  # noqa: E402
import instance.ports as ports_mod  # noqa: E402


class IdentityTest(unittest.TestCase):
    def test_hash_stable_et_court(self):
        h = identity.project_hash(Path("/home/alice/projet"))
        self.assertEqual(len(h), 6)
        self.assertEqual(h, identity.project_hash(Path("/home/alice/projet")))

    def test_hash_differe_par_chemin(self):
        a = identity.project_hash(Path("/home/alice/projet"))
        b = identity.project_hash(Path("/home/bob/projet"))
        self.assertNotEqual(a, b)

    def test_derivation_des_chemins(self):
        inst = identity.make_instance(Path("/home/alice/projet"), port=4096)
        self.assertEqual(inst.name, "projet")
        self.assertEqual(inst.instance_id, f"projet-{inst.hash6}")
        self.assertEqual(inst.env_file.name, f"projet-{inst.hash6}.env")
        self.assertEqual(inst.compose_project, f"opencode-projet-{inst.hash6}")
        self.assertEqual(inst.service_port, 14096)
        self.assertEqual(inst.config_dir, inst.home / ".config" / "opencode")
        self.assertEqual(inst.runner_socket, inst.home / "project-runner.sock")
        self.assertEqual(inst.host_runner_socket, inst.home / "host-runner.sock")
        self.assertEqual(inst.host_runner_pid_file, inst.home / "host-runner.pid")


class PortsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr, ports_mod, "PORTS_FILE", ports_mod.PORTS_FILE)
        ports_mod.PORTS_FILE = Path(self.tmp.name) / ".ports"

    def test_allocation_initiale(self):
        port = ports_mod.allocate_port(Path(self.tmp.name) / "proj")
        self.assertGreaterEqual(port, ports_mod.BASE_PORT)
        self.assertEqual(ports_mod.lookup_port(Path(self.tmp.name) / "proj"), port)

    def test_deux_projets_deux_ports(self):
        p1 = ports_mod.allocate_port(Path(self.tmp.name) / "proj1")
        p2 = ports_mod.allocate_port(Path(self.tmp.name) / "proj2")
        self.assertNotEqual(p1, p2)

    def test_reutilise_le_port_enregistre(self):
        p1 = ports_mod.allocate_port(Path(self.tmp.name) / "proj")
        p2 = ports_mod.allocate_port(Path(self.tmp.name) / "proj")
        self.assertEqual(p1, p2)

    def test_chemin_avec_espaces(self):
        spaced = Path(self.tmp.name) / "mon projet"
        port = ports_mod.allocate_port(spaced)
        self.assertEqual(ports_mod.lookup_port(spaced), port)

    def test_forget_supprime_la_ligne(self):
        proj = Path(self.tmp.name) / "proj"
        ports_mod.allocate_port(proj)
        ports_mod.forget_project(proj)
        self.assertIsNone(ports_mod.lookup_port(proj))


class EnvFileTest(unittest.TestCase):
    def test_read_env_file_ne_execute_pas(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Path(tmp) / "x.env"
            env.write_text(
                "OPENCODE_PROJECT=/p\n"
                "OPENCODE_PASSWORD=abc=def\n"
                "MALFORMED\n",
                encoding="utf-8",
            )
            values = __import__("instance.envfile", fromlist=["read_env_file"]).read_env_file(env)
            self.assertEqual(values["OPENCODE_PROJECT"], "/p")
            self.assertEqual(values["OPENCODE_PASSWORD"], "abc=def")
            self.assertNotIn("MALFORMED", values)


class ValidateContextReportTest(unittest.TestCase):
    """validate_settings_report : le code du validateur est rendu tel quel.

    Non-régression : un `SystemExit(message)` plantait l'appelant dans
    `int(exc.code)` — même défaut que l'adaptateur des commandes
    (`run_shim`), rencontré une seconde fois dans la session et durci
    plutôt que noté (règle frictions.md : promotion après récidive).
    """

    def setUp(self):
        self.instance = identity.make_instance(Path("/home/alice/projet"), port=4096)
        self.addCleanup(setattr, settings_mod, "settings_main", settings_mod.settings_main)

    def report(self, code):
        def fake_main(argv):
            raise SystemExit(code)

        settings_mod.settings_main = fake_main
        return settings_mod.validate_settings_report(self.instance)

    def test_code_entier_rendu_tel_quel(self):
        self.assertEqual(self.report(0), 0)
        self.assertEqual(self.report(2), 2)

    def test_sans_code_rend_zero(self):
        self.assertEqual(self.report(None), 0)

    def test_message_rend_erreur_sans_crash(self):
        self.assertEqual(self.report("usage : validateur"), 3)


if __name__ == "__main__":
    unittest.main()
