"""Tests de tools/instance (identité, registre de ports, environnement)."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import instance.settings as settings_mod  # noqa: E402
import instance.identity as identity  # noqa: E402
import instance.ports as ports_mod  # noqa: E402
import instance.envfile as envfile_mod  # noqa: E402
import common.paths as paths_mod  # noqa: E402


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


class AppContainerEnvTest(unittest.TestCase):
    """Propagation du conteneur applicatif vers `.env.d` (APP_SERVICE/APP_USER).

    Pourquoi : les runners n'ont pas PyYAML — le réglage `app_container`
    des settings leur est transporté par le fichier d'environnement,
    régénéré à chaque commande CLI. Ces tests verrouillent la chaîne
    settings → write_env → clés lues par project-runner/src/appstate.py.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr, identity, "HOME_BASE", identity.HOME_BASE)
        self.addCleanup(setattr, identity, "ENV_DIR", identity.ENV_DIR)
        self.addCleanup(setattr, envfile_mod, "ENV_DIR", envfile_mod.ENV_DIR)
        self.addCleanup(setattr, envfile_mod, "HOME_BASE", envfile_mod.HOME_BASE)
        self.addCleanup(setattr, ports_mod, "PORTS_FILE", ports_mod.PORTS_FILE)
        base = Path(self.tmp.name)
        identity.HOME_BASE = base / "homes"
        identity.ENV_DIR = base / "env.d"
        envfile_mod.HOME_BASE = base / "homes"
        envfile_mod.ENV_DIR = base / "env.d"
        ports_mod.PORTS_FILE = base / "homes" / ".ports"
        self.project = base / "projet"
        self.project.mkdir()
        self.instance = identity.make_instance(self.project, port=4096)
        self.instance.config_dir.mkdir(parents=True)

    def _settings(self, text):
        (self.instance.config_dir / "project-settings.yaml").write_text(
            text, encoding="utf-8")

    def test_reglages_lus_du_settings(self):
        self._settings(
            'app_container:\n  service: "skill-distiller"\n  user: "1000"\n')
        self.assertEqual(
            envfile_mod._app_container_settings(self.instance),
            ("skill-distiller", "1000"))

    def test_repli_sur_le_miroir_agent(self):
        agent = self.project / "agent" / "settings"
        agent.mkdir(parents=True)
        (agent / "project-settings.yaml").write_text(
            'app_container:\n  service: "web"\n', encoding="utf-8")
        self.assertEqual(
            envfile_mod._app_container_settings(self.instance), ("web", "app"))

    def test_defauts_sans_reglage(self):
        self._settings('project:\n  name: "x"\n')
        self.assertEqual(
            envfile_mod._app_container_settings(self.instance), ("app", "app"))

    def test_write_env_propage_les_cles(self):
        self._settings(
            'app_container:\n  service: "skill-distiller"\n  user: "1000"\n')
        inst = envfile_mod.write_env(self.project)
        values = envfile_mod.read_env_file(inst.env_file)
        self.assertEqual(values["APP_SERVICE"], "skill-distiller")
        self.assertEqual(values["APP_USER"], "1000")

    def test_write_env_ecrit_les_defauts(self):
        inst = envfile_mod.write_env(self.project)
        values = envfile_mod.read_env_file(inst.env_file)
        self.assertEqual(values["APP_SERVICE"], "app")
        self.assertEqual(values["APP_USER"], "app")


class SkillDistillerPortEnvTest(unittest.TestCase):
    """Clé de port du sidecar skill-distiller dans `.env.d` (2026-11-27).

    Pourquoi : le module skill-distiller publie son sidecar MCP sur
    127.0.0.1 ; le port doit être unique par instance (deux instances
    avec le module actif ne doivent pas collisionner) et connu de
    l'instance elle-même (interpolation `{env:…}` du mcp.jsonc). Le
    fichier d'env, réécrit à chaque commande, est le seul endroit où
    cette valeur dérivée peut vivre — une valeur ajoutée à la main y
    serait effacée. Test de non-régression : la clé disparaissant du
    fichier, le sidecar démarre sur un port absent de la config et le
    MCP reste injoignable.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr, identity, "HOME_BASE", identity.HOME_BASE)
        self.addCleanup(setattr, identity, "ENV_DIR", identity.ENV_DIR)
        self.addCleanup(setattr, envfile_mod, "ENV_DIR", envfile_mod.ENV_DIR)
        self.addCleanup(setattr, envfile_mod, "HOME_BASE", envfile_mod.HOME_BASE)
        self.addCleanup(setattr, ports_mod, "PORTS_FILE", ports_mod.PORTS_FILE)
        base = Path(self.tmp.name)
        identity.HOME_BASE = base / "homes"
        identity.ENV_DIR = base / "env.d"
        envfile_mod.HOME_BASE = base / "homes"
        envfile_mod.ENV_DIR = base / "env.d"
        ports_mod.PORTS_FILE = base / "homes" / ".ports"
        self.project = base / "projet"
        self.project.mkdir()

    def test_cle_derivee_du_port_d_instance(self):
        inst = envfile_mod.write_env(self.project)
        values = envfile_mod.read_env_file(inst.env_file)
        self.assertEqual(
            values["SKILL_DISTILLER_MCP_PORT"],
            str(inst.port + paths_mod.SKILL_DISTILLER_PORT_OFFSET))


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
