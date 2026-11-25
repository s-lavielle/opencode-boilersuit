"""Tests de la migration des instances « contexte projet » → « settings ».

Non-régression (2026-11-25) : le renommage de vocabulaire laisse des
instances en **état mixte** — anciens et nouveaux fichiers coexistants,
l'ancien squelette vide ayant été recopié par une génération d'outillage
antérieure (constaté sur Refonte STGS : le squelette `project-context.yaml`
cachait les settings remplis de `project-settings.yaml`). La migration doit
nettoyer squelettes et copies régénérées, préserver toute donnée divergente
et ne rien perdre — ni les contextes de session de `agent/context/`.
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import instance.identity as identity  # noqa: E402
import instance.settings as settings_mod  # noqa: E402

REMPLI = "project:\n  name: \"Refonte STGS\"\nurls:\n  local: \"http://localhost:8089\"\n"
AUTRE = "project:\n  name: \"Autre nom\"\n"
SQUELETTE = "project:\n  name: \"\"\nurls:\n  local: \"\"\n"


class MigrationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr, identity, "HOME_BASE", identity.HOME_BASE)
        identity.HOME_BASE = Path(self.tmp.name) / "homes"
        self.project = Path(self.tmp.name) / "projet"
        self.project.mkdir()
        self.instance = identity.make_instance(self.project, port=4096)
        self.config_dir = self.instance.config_dir
        self.config_dir.mkdir(parents=True)

    def migrate(self):
        settings_mod.migrate_instance_settings(self.instance)

    # ------------------------------------------------------ renommage simple

    def test_renommage_config_conserve_les_donnees(self):
        (self.config_dir / "project-context.yaml").write_text(REMPLI)
        (self.config_dir / "project-context.status").write_text("state=complete\n")
        (self.config_dir / "contexts.yaml").write_text("enabled:\ndisabled:\n")
        self.migrate()
        self.assertEqual(
            (self.config_dir / "project-settings.yaml").read_text(), REMPLI)
        self.assertEqual(
            (self.config_dir / "settings.yaml").read_text(),
            "enabled:\ndisabled:\n")
        self.assertFalse((self.config_dir / "project-context.yaml").exists())
        self.assertFalse((self.config_dir / "contexts.yaml").exists())

    def test_renommage_miroirs_preserve_les_contextes_de_session(self):
        old_agent = self.project / "agent" / "context"
        old_agent.mkdir(parents=True)
        (old_agent / "project-context.yaml").write_text(REMPLI)
        (old_agent / "project-context.status").write_text("state=complete\n")
        (old_agent / "261.md").write_text("# Contexte du ticket 261\n")
        self.migrate()
        new_agent = self.project / "agent" / "settings"
        self.assertEqual((new_agent / "project-settings.yaml").read_text(), REMPLI)
        self.assertTrue((new_agent / "project-settings.status").is_file())
        self.assertEqual(
            (old_agent / "261.md").read_text(), "# Contexte du ticket 261\n")
        self.assertFalse((old_agent / "project-context.yaml").exists())

    # ------------------------------------------------------------ état mixte

    def test_etat_mixte_squelette_legacy_retire(self):
        # Le cas Refonte STGS : squelette recopié à côté des vraies données.
        (self.config_dir / "project-settings.yaml").write_text(REMPLI)
        (self.config_dir / "project-context.yaml").write_text(SQUELETTE)
        self.migrate()
        self.assertEqual(
            (self.config_dir / "project-settings.yaml").read_text(), REMPLI)
        self.assertFalse((self.config_dir / "project-context.yaml").exists())

    def test_etat_mixte_copie_regénérée_retirée(self):
        (self.config_dir / "project-settings.status").write_text("state=complete\n")
        (self.config_dir / "project-context.status").write_text("state=incomplete\n")
        self.migrate()
        self.assertEqual(
            (self.config_dir / "project-settings.status").read_text(),
            "state=complete\n")
        self.assertFalse((self.config_dir / "project-context.status").exists())

    def test_squelette_avec_valeurs_par_defaut_du_gabarit(self):
        # Non-régression : le squelette du gabarit porte `exchange_dir:
        # "tmp"` (valeur par défaut) — pris pour des données, le fichier
        # legacy était conservé et signalé (cas Refonte STGS).
        (self.config_dir / "project-settings.yaml").write_text(REMPLI)
        (self.config_dir / "project-context.yaml").write_text(
            'project:\n  name: ""\nconventions:\n  exchange_dir: "tmp"\n')
        self.migrate()
        self.assertFalse((self.config_dir / "project-context.yaml").exists())
        self.assertEqual(
            (self.config_dir / "project-settings.yaml").read_text(), REMPLI)

    def test_etat_mixte_donnees_divergentes_jamais_supprimees(self):
        (self.config_dir / "project-settings.yaml").write_text(REMPLI)
        (self.config_dir / "project-context.yaml").write_text(AUTRE)
        self.migrate()
        self.assertEqual(
            (self.config_dir / "project-settings.yaml").read_text(), REMPLI)
        self.assertEqual(
            (self.config_dir / "project-context.yaml").read_text(), AUTRE)

    def test_manifeste_mixte_conserve(self):
        (self.config_dir / "settings.yaml").write_text("enabled: []\n")
        (self.config_dir / "contexts.yaml").write_text("enabled: [git-base]\n")
        self.migrate()
        self.assertEqual(
            (self.config_dir / "settings.yaml").read_text(), "enabled: []\n")
        self.assertEqual(
            (self.config_dir / "contexts.yaml").read_text(),
            "enabled: [git-base]\n")

    # ----------------------------------------------------------- généralités

    def test_copie_de_regle_perimee_retiree(self):
        rules_dir = self.config_dir / "rules"
        rules_dir.mkdir()
        (rules_dir / "contexte-projet.md").write_text("# Ancienne règle\n")
        (rules_dir / "settings-projet.md").write_text("# Nouvelle règle\n")
        (rules_dir / "commits.md").write_text("# Règle personnelle ?\n")
        self.migrate()
        self.assertFalse((rules_dir / "contexte-projet.md").exists())
        self.assertTrue((rules_dir / "settings-projet.md").is_file())
        self.assertTrue((rules_dir / "commits.md").is_file())

    def test_idempotence(self):
        (self.config_dir / "project-context.yaml").write_text(REMPLI)
        (self.config_dir / "contexts.yaml").write_text("enabled:\n")
        self.migrate()
        apres = sorted(p.name for p in self.config_dir.iterdir())
        self.migrate()
        self.assertEqual(sorted(p.name for p in self.config_dir.iterdir()), apres)

    def test_repli_lecture_sur_l_ancien_nom(self):
        legacy = self.config_dir / "project-context.yaml"
        legacy.write_text(REMPLI)
        self.assertEqual(settings_mod._settings_file(self.instance), legacy)
        self.migrate()
        self.assertEqual(settings_mod._settings_file(self.instance),
                         self.instance.settings_file)


if __name__ == "__main__":
    unittest.main()
