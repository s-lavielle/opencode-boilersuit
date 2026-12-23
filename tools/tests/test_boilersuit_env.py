#!/usr/bin/env python3
"""Contrat du fichier unique de variables (~/.config/opencode/boilersuit.env).

Pourquoi : le socle lit les variables à des chemins de fichiers fixes ;
le fichier unique (2026-12-21) rend la présence des fichiers par famille
obsolète comme critère de prérequis — ce sont les variables qui comptent,
où qu'elles soient écrites. Ces tests protègent deux régressions
possibles : (1) compose.yaml re-rend obligatoire un fichier par famille
(casserait le fichier unique), (2) check_requires revient à la présence
des fichiers (fausses alertes sur une installation au fichier unique).

Lancement :
    python3 -m unittest discover -s tools/tests -t tools
ou
    python3 tools/tests/test_boilersuit_env.py
"""

import os
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.paths import CONFIG_TEMPLATE_DIR, REPO_ROOT  # noqa: E402
from common.yaml import load_yaml_file  # noqa: E402
from module_config.requires import check_requires  # noqa: E402
from runner.health import config_env_vars  # noqa: E402


def fake_module(env=(), files=()):
    """Module factice : check_requires ne lit que requires_env et requires_files."""
    return types.SimpleNamespace(requires_env=list(env), requires_files=list(files))


class TestCheckRequires(unittest.TestCase):
    """Le prérequis porte sur les variables, où qu'elles soient écrites."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home, True)

    def _write(self, rel, content):
        path = self.home / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_fichier_unique_couvre_les_fichiers_absents(self):
        self._write(".config/opencode/boilersuit.env",
                    "ALPHA_TOKEN=x\nBETA_KEY=y\n")
        mod = fake_module(
            env=["ALPHA_TOKEN", "BETA_KEY"],
            files=["~/.config/opencode/t.alpha-mcp.env",
                   "~/.config/opencode/t.beta-mcp.env"])
        self.assertEqual(check_requires(mod, self.home), [])

    def test_variables_absentes_signalees(self):
        mod = fake_module(env=["ALPHA_TOKEN"],
                          files=["~/.config/opencode/t.alpha-mcp.env"])
        details = check_requires(mod, self.home)
        self.assertEqual(len(details), 1)
        self.assertIn("variables manquantes", details[0])
        self.assertIn("ALPHA_TOKEN", details[0])

    def test_schema_historique_fichier_par_famille(self):
        self._write(".config/opencode/t.alpha-mcp.env", "ALPHA_TOKEN=x\n")
        mod = fake_module(env=["ALPHA_TOKEN"],
                          files=["~/.config/opencode/t.alpha-mcp.env"])
        self.assertEqual(check_requires(mod, self.home), [])

    def test_fichier_hors_env_toujours_exige(self):
        # mareurs/thunderbird-mcp : répertoire et fichier d'auth, pas des
        # variables — le fichier unique ne les couvre pas.
        mod = fake_module(files=["~/thunderbird-mcp", "~/.thunderbird-mcp-auth"])
        details = check_requires(mod, self.home)
        self.assertEqual(details, [
            "fichier hôte manquant — ~/thunderbird-mcp",
            "fichier hôte manquant — ~/.thunderbird-mcp-auth",
        ])

    def test_fichier_env_sans_noms_declares_exige(self):
        mod = fake_module(files=["~/.config/opencode/t.alpha-mcp.env"])
        self.assertEqual(check_requires(mod, self.home),
                         ["fichier hôte manquant — ~/.config/opencode/t.alpha-mcp.env"])


class TestContratCompose(unittest.TestCase):
    """compose.yaml doit laisser tout fichier de variables facultatif."""

    def test_fichier_unique_declare_et_fichiers_facultatifs(self):
        data = load_yaml_file(REPO_ROOT / "compose.yaml")
        entries = data["services"]["opencode"]["env_file"]
        paths = [e["path"] for e in entries]
        self.assertTrue(
            any(p.endswith("boilersuit.env") for p in paths),
            "le fichier unique boilersuit.env doit être déclaré")
        for e in entries:
            self.assertIn(
                e.get("required", True), (False, "false"),
                f"{e['path']} doit être required: false — sinon le fichier "
                "unique ne suffit pas (Compose échouerait sur les autres)")


class TestVariablesDeConfig(unittest.TestCase):
    """Ce sont les variables référencées par la config qui sont exigées."""

    def test_variables_referencées(self):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".jsonc", delete=False,
                encoding="utf-8") as f:
            f.write('// config\n{"providers": {"x": {"apiKey": "{env:CLE_X}"}},'
                    ' "model": "{env:CLE_Y}"}\n')
            path = Path(f.name)
        self.addCleanup(os.unlink, path)
        self.assertEqual(config_env_vars(path), ["CLE_X", "CLE_Y"])

    def test_les_commentaires_ne_referencent_rien(self):
        """Un `{env:…}` cité dans un commentaire n'exige aucune variable.

        Protège le cas rencontré le 2026-12-23 : la doc du gabarit parle
        de {env:VAR} et le diagnostic réclamait une variable nommée VAR.
        """
        with tempfile.NamedTemporaryFile(
                "w", suffix=".jsonc", delete=False,
                encoding="utf-8") as f:
            f.write('// citer {env:DANS_COMMENTAIRE} ne réclame rien\n'
                    '{"providers": {"x": {"apiKey": "{env:CLE_X}"}}}\n')
            path = Path(f.name)
        self.addCleanup(os.unlink, path)
        self.assertEqual(config_env_vars(path), ["CLE_X"])

    def test_template_reel_sans_cle(self):
        """Contrat « installation vanilla » (2026-12-23) : le gabarit ne
        référence aucune clé de provider — les variables n'apparaissent
        qu'après `boilersuit provider add` (lot commande-provider). Un
        gabarit qui redeviendrait exigeant (clé réclamée à l'installation)
        romprait ce contrat."""
        names = config_env_vars(CONFIG_TEMPLATE_DIR / "opencode.jsonc")
        self.assertEqual(names, [])


if __name__ == "__main__":
    unittest.main()
