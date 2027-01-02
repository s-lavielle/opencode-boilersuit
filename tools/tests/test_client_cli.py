"""Tests de tools/cli/commands/client.py (procédure du client graphique).

Pourquoi : la commande ne peut rien exécuter sur l'hôte elle-même — elle
vit dans l'image d'outillage et s'appuie sur l'alias déclaré du relais.
Sa valeur tient dans ce qu'elle affiche (plateforme, bon build, repli
manuel), dans ce qu'elle lit (version de référence, serveur d'instance)
et dans l'argv qu'elle tire du catalogue — ces tests verrouillent le
choix du build, l'expansion de l'alias, le verdict de phase et les
refus d'usage.
"""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cli.commands import client as cl  # noqa: E402
from common.errors import CommandError  # noqa: E402


def call(args: list[str]) -> tuple[int, str]:
    """Exécute cmd_client, capture sa sortie — retourne (code, sortie)."""
    out = io.StringIO()
    with redirect_stdout(out):
        code = cl.cmd_client(args)
    return code, out.getvalue()


def patched(machine: str = "x86_64", reference: str = "2.3.2"):
    """Contextes mockés : plateforme et version de référence fixes."""
    return (
        mock.patch.object(cl, "_target", return_value=cl._target(machine)),
        mock.patch.object(cl, "reference_version", return_value=reference),
    )


class TargetTest(unittest.TestCase):
    def test_amd64(self):
        self.assertEqual(cl._target("x86_64"), "linux-amd64")
        self.assertEqual(cl._target("amd64"), "linux-amd64")

    def test_arm64(self):
        self.assertEqual(cl._target("aarch64"), "linux-arm64")
        self.assertEqual(cl._target("arm64"), "linux-arm64")

    def test_architecture_inconnue(self):
        with self.assertRaises(CommandError):
            cl._target("riscv64")


class ReferenceVersionTest(unittest.TestCase):
    def test_lue_dans_le_dockerfile(self):
        with tempfile.TemporaryDirectory() as tmp:
            dockerfile = Path(tmp) / "Dockerfile"
            dockerfile.write_text("FROM x\nARG OPENCODE_VERSION=2.3.2\n", encoding="utf-8")
            self.assertEqual(cl.reference_version(dockerfile), "2.3.2")

    def test_absente(self):
        with tempfile.TemporaryDirectory() as tmp:
            dockerfile = Path(tmp) / "Dockerfile"
            dockerfile.write_text("FROM x\n", encoding="utf-8")
            self.assertEqual(cl.reference_version(dockerfile), "")

    def test_fichier_manquant(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(cl.reference_version(Path(tmp) / "absent"), "")


class AliasCatalogTest(unittest.TestCase):
    """L'argv d'installation vient du YAML déclaré — jamais recopié."""

    def test_argv_tire_du_catalogue(self):
        alias = cl.install_alias()
        self.assertEqual(alias.relay, "host")
        deb = Path("/x/tmp/opencode-desktop-linux-amd64.deb")
        argv = cl.install_argv(alias, deb)
        self.assertEqual(argv[0], "pkexec")
        self.assertEqual(argv[1], "/bin/bash")
        self.assertIn("{chemin}", alias.argv)
        self.assertEqual(argv[-1], str(deb))

    def test_chemin_hors_format_refuse(self):
        alias = cl.install_alias()
        with self.assertRaises(CommandError):
            cl.install_argv(alias, Path("/x/evil.deb"))

    def test_alias_absent_du_socle(self):
        with mock.patch.object(cl.sources, "load_socle", return_value={}):
            with self.assertRaises(CommandError):
                cl.install_alias()


class UsageTest(unittest.TestCase):
    def test_refus(self):
        for args in ([], ["autre"], ["status", "--inconnu"],
                     ["status", "a", "b"], ["install", "--inconnu"]):
            with self.assertRaises(CommandError, msg=args):
                cl.cmd_client(args)


class StatusTest(unittest.TestCase):
    def test_sans_projet(self):
        target, reference = patched()
        with target, reference:
            code, out = call(["status"])
        self.assertEqual(code, 0)
        self.assertIn("linux-amd64", out)
        self.assertIn("2.3.2", out)
        self.assertIn("opencode-desktop-linux-amd64.deb", out)
        self.assertIn("dpkg -l | grep -i opencode", out)

    def test_projet_en_phase(self):
        inst = mock.Mock(port=4101, password="mdp")
        target, reference = patched()
        with target, reference, \
                mock.patch.object(cl, "resolve_project", return_value=Path("/projet")), \
                mock.patch.object(cl, "write_env", return_value=inst), \
                mock.patch.object(cl, "_server_version", return_value=("2.3.2", "")):
            code, out = call(["status", "/projet"])
        self.assertEqual(code, 0)
        self.assertIn("http://127.0.0.1:4101", out)
        self.assertIn("en phase avec la référence", out)

    def test_projet_en_ecart(self):
        inst = mock.Mock(port=4101, password="mdp")
        target, reference = patched()
        with target, reference, \
                mock.patch.object(cl, "resolve_project", return_value=Path("/projet")), \
                mock.patch.object(cl, "write_env", return_value=inst), \
                mock.patch.object(cl, "_server_version", return_value=("2.3.1", "")):
            code, out = call(["status", "/projet"])
        self.assertEqual(code, 0)
        self.assertIn("en écart avec la référence 2.3.2", out)

    def test_projet_serveur_injoignable(self):
        inst = mock.Mock(port=4101, password="mdp")
        target, reference = patched()
        with target, reference, \
                mock.patch.object(cl, "resolve_project", return_value=Path("/projet")), \
                mock.patch.object(cl, "write_env", return_value=inst), \
                mock.patch.object(cl, "_server_version", return_value=("", "refused")):
            code, out = call(["status", "/projet"])
        self.assertEqual(code, 0)
        self.assertIn("injoignable", out)


class InstallTest(unittest.TestCase):
    def test_manuel_n_execute_rien(self):
        target, reference = patched()
        with target, reference, \
                mock.patch.object(cl, "_download") as dl, \
                mock.patch.object(cl, "_host_install") as relay:
            code, out = call(["install", "--manuel"])
        self.assertEqual(code, 0)
        dl.assert_not_called()
        relay.assert_not_called()
        self.assertIn("curl -fL -o tmp/opencode-desktop-linux-amd64.deb", out)
        self.assertIn("sudo apt install ./tmp/opencode-desktop-linux-amd64.deb", out)
        self.assertIn("sudo apt remove --purge", out)

    def test_telecharge_et_installe_sur_l_hote(self):
        target, reference = patched()
        with target, reference, \
                mock.patch.object(cl, "_download", return_value=12 * 1024 * 1024) as dl, \
                mock.patch.object(cl, "_host_install", return_value=(True, "apt-get: ok")) as relay:
            code, out = call(["install"])
        self.assertEqual(code, 0)
        dl.assert_called_once()
        url, dest = dl.call_args[0]
        self.assertTrue(url.endswith("opencode-desktop-linux-amd64.deb"), url)
        self.assertEqual(dest.name, "opencode-desktop-linux-amd64.deb")
        relay.assert_called_once_with(dest)
        self.assertIn("Téléchargé : tmp/opencode-desktop-linux-amd64.deb (12 Mo)", out)
        self.assertIn("Client installé sur l'hôte", out)
        self.assertIn("Vérification :", out)

    def test_relais_echoue_repli_manuel(self):
        target, reference = patched()
        with target, reference, \
                mock.patch.object(cl, "_download", return_value=1024), \
                mock.patch.object(cl, "_host_install", return_value=(False, "pkexec annulé")):
            code, out = call(["install"])
        self.assertEqual(code, 1)
        self.assertIn("Installation automatique impossible", out)
        self.assertIn("pkexec annulé", out)
        self.assertIn("Procédure manuelle", out)
        self.assertIn("sudo apt install ./tmp/opencode-desktop-linux-amd64.deb", out)


if __name__ == "__main__":
    unittest.main()
