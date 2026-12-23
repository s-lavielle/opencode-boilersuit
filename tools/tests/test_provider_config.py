"""Tests de tools/provider_config.py et de la commande `provider`.

Ce qu'ils protègent : le contrat « aucune API d'inférence par défaut » —
le gabarit reste vanilla tant que la commande n'a rien écrit — et la
fidélité des presets (le bloc `mimo` régénéré est celui qui tourne, copie
conforme de l'ancien gabarit avant retrait). Un gabarit qui repartirait
avec un provider par défaut, ou une clé écrite en clair, serait une
régression de conception et de sécurité.
"""

import contextlib
import io
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.errors import CommandError  # noqa: E402
import provider_config  # noqa: E402
from provider_config import (  # noqa: E402
    PRESETS,
    ProviderSpec,
    add_provider,
    providers_view,
    read_config,
    remove_provider,
    TEMPLATE_CONFIG,
)

# Copie conforme de l'ancien bloc `mimo` du gabarit, avant son retrait :
# le preset doit régénérer exactement ce qui tourne aujourd'hui.
MIMO_ATTENDU = {
    "name": "MiMo (Token Plan)",
    "package": "aisdk:@ai-sdk/openai-compatible",
    "settings": {
        "baseURL": "https://token-plan-ams.xiaomimimo.com/v1",
        "apiKey": "{env:MIMO_API_KEY}",
    },
    "models": {
        "mimo-v2.6-pro": {
            "name": "mimo-v2.6-pro",
            "capabilities": {
                "tools": True,
                "input": ["text", "image"],
                "output": ["text"],
            },
            "limit": {"context": 1048576, "output": 131072},
        },
        "mimo-v2.6-flash": {
            "name": "mimo-v2.6-flash",
            "capabilities": {
                "tools": True,
                "input": ["text", "image"],
                "output": ["text"],
            },
            "limit": {"context": 1048576, "output": 131072},
        },
    },
}

CLE_EN_CLAIR = re.compile(r'"apiKey":\s*"(?!\{env:)[^"]+"')


class GabaritVanillaTest(unittest.TestCase):
    """Le gabarit du dépôt n'embarque aucune API d'inférence."""

    def test_aucun_provider_par_defaut(self):
        _, data = read_config(TEMPLATE_CONFIG)
        self.assertEqual(data.get("providers"), {})
        for attendu in ("mimo", "ovhcloud"):
            self.assertNotIn(attendu, data.get("providers", {}))

    def test_aucun_modele_par_defaut(self):
        _, data = read_config(TEMPLATE_CONFIG)
        self.assertNotIn("model", data)
        self.assertNotIn("agents", data)

    def test_marqueurs_de_region_presents(self):
        text = TEMPLATE_CONFIG.read_text(encoding="utf-8")
        self.assertIn("// BEGIN providers", text)
        self.assertIn("// END providers", text)

    def test_aucune_cle_en_clair(self):
        text = TEMPLATE_CONFIG.read_text(encoding="utf-8")
        self.assertIsNone(CLE_EN_CLAIR.search(text))


class AddTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = Path(self.tmp.name) / "opencode.jsonc"
        shutil.copy(TEMPLATE_CONFIG, self.config)

    def test_preset_mimo_reproduit_l_ancien_bloc(self):
        result = add_provider(ProviderSpec(id="mimo", preset="mimo"),
                              config=self.config)
        _, data = read_config(self.config)
        self.assertEqual(data["providers"]["mimo"], MIMO_ATTENDU)
        self.assertEqual(result.models, ("mimo-v2.6-pro", "mimo-v2.6-flash"))
        self.assertEqual(result.default_model, "mimo/mimo-v2.6-pro")
        self.assertEqual(result.title_model, "mimo/mimo-v2.6-flash")
        self.assertEqual(result.api_key_env, "MIMO_API_KEY")

    def test_preset_mimo_pose_les_defauts(self):
        add_provider(ProviderSpec(id="mimo", preset="mimo"), config=self.config)
        _, data = read_config(self.config)
        self.assertEqual(data["model"], "mimo/mimo-v2.6-pro")
        self.assertEqual(data["agents"]["title"]["model"],
                         "mimo/mimo-v2.6-flash")

    def test_saisie_libre(self):
        result = add_provider(
            ProviderSpec(id="gw", name="Ma passerelle",
                         base_url="https://gw.example/v1",
                         api_key_env="GW_KEY", models=("coder",),
                         default_model="gw/coder"),
            config=self.config)
        _, data = read_config(self.config)
        entry = data["providers"]["gw"]
        self.assertEqual(entry["settings"]["baseURL"], "https://gw.example/v1")
        self.assertEqual(entry["settings"]["apiKey"], "{env:GW_KEY}")
        self.assertEqual(entry["models"], {"coder": {}})
        self.assertEqual(data["model"], "gw/coder")
        self.assertEqual(result.api_key_env, "GW_KEY")

    def test_aucune_cle_en_clair_ecrite(self):
        add_provider(ProviderSpec(id="gw", base_url="https://gw.example/v1",
                                  api_key_env="GW_KEY", models=("coder",)),
                     config=self.config)
        text = self.config.read_text(encoding="utf-8")
        self.assertIsNone(CLE_EN_CLAIR.search(text))

    def test_doublon_refuse_puis_remplace(self):
        add_provider(ProviderSpec(id="mimo", preset="mimo"), config=self.config)
        with self.assertRaises(CommandError):
            add_provider(ProviderSpec(id="mimo", preset="ovhcloud"),
                         config=self.config)
        result = add_provider(ProviderSpec(id="mimo", preset="ovhcloud",
                                           replace=True), config=self.config)
        self.assertTrue(result.replaced)
        _, data = read_config(self.config)
        self.assertNotIn("models", data["providers"]["mimo"])

    def test_identifiant_invalide(self):
        with self.assertRaises(CommandError):
            add_provider(ProviderSpec(id="Ma Passerelle", preset="mimo"),
                         config=self.config)

    def test_variable_invalide(self):
        with self.assertRaises(CommandError):
            add_provider(ProviderSpec(id="gw", base_url="https://gw/v1",
                                      api_key_env="ma-cle",
                                      models=("coder",)), config=self.config)

    def test_reference_modele_invalide(self):
        with self.assertRaises(CommandError):
            add_provider(ProviderSpec(id="mimo", preset="mimo",
                                      default_model="mimo sans barre"),
                         config=self.config)

    def test_preset_inconnu(self):
        with self.assertRaises(CommandError):
            add_provider(ProviderSpec(id="x", preset="inconnu"),
                         config=self.config)

    def test_preset_openai_compatible_exige_url_et_modele(self):
        with self.assertRaises(CommandError):
            add_provider(ProviderSpec(id="x", preset="openai-compatible"),
                         config=self.config)
        result = add_provider(
            ProviderSpec(id="x", preset="openai-compatible",
                         base_url="https://llm/v1", api_key_env="X_KEY",
                         models=("coder",)), config=self.config)
        self.assertEqual(result.models, ("coder",))

    def test_provider_vide_refuse(self):
        with self.assertRaises(CommandError):
            add_provider(ProviderSpec(id="x"), config=self.config)

    def test_les_presets_connaissent_leur_defaut(self):
        self.assertEqual(PRESETS["mimo"]["entry"], MIMO_ATTENDU)
        self.assertEqual(PRESETS["mimo"]["default_model"], "mimo/mimo-v2.6-pro")
        self.assertEqual(PRESETS["mimo"]["title_model"], "mimo/mimo-v2.6-flash")


class RemoveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = Path(self.tmp.name) / "opencode.jsonc"
        shutil.copy(TEMPLATE_CONFIG, self.config)

    def test_remove_nettoie_les_defauts(self):
        add_provider(ProviderSpec(id="mimo", preset="mimo"), config=self.config)
        result = remove_provider("mimo", config=self.config)
        self.assertEqual(result.cleared, ("model", "agents.title.model"))
        _, data = read_config(self.config)
        self.assertEqual(data["providers"], {})
        self.assertNotIn("model", data)
        self.assertNotIn("agents", data)

    def test_remove_garde_les_defauts_etrangers(self):
        add_provider(ProviderSpec(id="mimo", preset="mimo"), config=self.config)
        add_provider(ProviderSpec(id="gw", base_url="https://gw/v1",
                                  api_key_env="GW_KEY", models=("coder",),
                                  default_model="gw/coder"), config=self.config)
        result = remove_provider("gw", config=self.config)
        self.assertEqual(result.cleared, ("model",))
        _, data = read_config(self.config)
        self.assertIn("mimo", data["providers"])
        self.assertEqual(data["agents"]["title"]["model"],
                         "mimo/mimo-v2.6-flash")

    def test_remove_inconnu(self):
        with self.assertRaises(CommandError):
            remove_provider("personne", config=self.config)

    def test_aller_retour_rend_le_gabarit_vanilla(self):
        original = self.config.read_text(encoding="utf-8")
        add_provider(ProviderSpec(id="mimo", preset="mimo"), config=self.config)
        remove_provider("mimo", config=self.config)
        self.assertEqual(self.config.read_text(encoding="utf-8"), original)


class RegionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = Path(self.tmp.name) / "opencode.jsonc"

    def test_cle_sans_marqueurs_devient_region(self):
        self.config.write_text(
            '{\n  "$schema": "https://opencode.ai/config.json",\n'
            '  // commentaire conservé\n'
            '  "providers": {"vieux": {"settings": {}}},\n'
            '  "mcp": {"servers": {}}\n}\n', encoding="utf-8")
        add_provider(ProviderSpec(id="mimo", preset="mimo"), config=self.config)
        text = self.config.read_text(encoding="utf-8")
        self.assertIn("// BEGIN providers", text)
        self.assertIn("// END providers", text)
        self.assertEqual(text.count('"providers"'), 1)  # pas de doublon
        self.assertIn("commentaire conservé", text)

    def test_config_artisanale_sans_cle(self):
        self.config.write_text(
            '{\n  "$schema": "https://opencode.ai/config.json",\n'
            '  "mcp": {"servers": {}}\n}\n', encoding="utf-8")
        add_provider(ProviderSpec(id="mimo", preset="mimo"), config=self.config)
        _, data = read_config(self.config)
        self.assertIn("mimo", data["providers"])

    def test_vues_et_defauts(self):
        shutil.copy(TEMPLATE_CONFIG, self.config)
        view = providers_view(self.config)
        self.assertEqual(view.providers, {})
        self.assertIsNone(view.model)
        add_provider(ProviderSpec(id="mimo", preset="mimo"), config=self.config)
        view = providers_view(self.config)
        self.assertEqual(view.model, "mimo/mimo-v2.6-pro")
        self.assertEqual(view.title_model, "mimo/mimo-v2.6-flash")


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = Path(self.tmp.name) / "opencode.jsonc"
        shutil.copy(TEMPLATE_CONFIG, self.config)
        patcher = mock.patch.object(provider_config, "TEMPLATE_CONFIG",
                                    self.config)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _run(self, args):
        from cli.commands.provider import cmd_provider

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cmd_provider(args)
        return code, out.getvalue()

    def test_add_list_remove(self):
        code, out = self._run(["add", "mimo", "--preset", "mimo"])
        self.assertEqual(code, 0)
        self.assertIn("mimo", out)
        code, out = self._run(["list"])
        self.assertEqual(code, 0)
        self.assertIn("mimo", out)
        self.assertIn("mimo-v2.6-pro", out)
        code, out = self._run(["remove", "mimo"])
        self.assertEqual(code, 0)
        _, data = read_config(self.config)
        self.assertEqual(data["providers"], {})

    def test_option_inconnue(self):
        from cli.commands.provider import cmd_provider

        with self.assertRaises(CommandError):
            cmd_provider(["add", "x", "--inconnu", "1"])

    def test_usage_sans_action(self):
        from cli.commands.provider import cmd_provider

        with self.assertRaises(CommandError):
            cmd_provider([])


if __name__ == "__main__":
    unittest.main()
