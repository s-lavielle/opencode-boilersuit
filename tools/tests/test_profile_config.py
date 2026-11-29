#!/usr/bin/env python3
"""Tests unaires de tools/profile_config/.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_profile_config.py
"""

import argparse
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import plugin_config  # noqa: E402
import profile_config as pc  # noqa: E402
from common.sources import SourceError  # noqa: E402
from deps.apply import Snapshot  # noqa: E402
from profile_config import sync as profile_sync  # noqa: E402

PROFILES_YAML = """\
# Catalogue de test.
profiles:
  prep:
    description: "Préparation"
    includes:
      skills:
        - demarrer
      rules:
        - contexte
  dev:
    default: true
    description: Développement
    includes:
      modules:
        - runner
      skills:
        - demarrer
        - fenetre
      rules:
        - commits
"""

EMPTY_INCLUDES = {"modules": [], "skills": [], "rules": [], "settings": []}


class Device:
    """Asset factice : `.depends`, `.is_default` et les compétences sont lus."""

    def __init__(self, name, depends=None, default=False,
                 capabilities=(), depends_capabilities=()):
        self.name = name
        self.depends = depends or dict(EMPTY_INCLUDES)
        self.is_default = default
        self.capabilities = list(capabilities)
        self.depends_capabilities = list(depends_capabilities)


def depends(modules=(), skills=(), rules=(), settings=()):
    return {"modules": list(modules), "skills": list(skills),
            "rules": list(rules), "settings": list(settings)}


def make_profiles_file(path: Path, text: str = PROFILES_YAML) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def make_snap(config_dir, modules=(), skills=(), rules=(), settings=(),
              wanted=None, present=None):
    """Snapshot explicite pour les tests (états fournis ou calculés)."""
    mods = {m.name if isinstance(m, Device) else m: (m if isinstance(m, Device) else Device(m))
            for m in modules}
    sks = {s.name if isinstance(s, Device) else s: (s if isinstance(s, Device) else Device(s))
           for s in skills}
    rls = {r.name if isinstance(r, Device) else r: (r if isinstance(r, Device) else Device(r))
           for r in rules}
    ctxs = {c.name if isinstance(c, Device) else c: (c if isinstance(c, Device) else Device(c))
            for c in settings}
    wanted = wanted or {"module": set(mods), "skill": set(sks),
                        "rule": set(rls), "settings": set(ctxs)}
    present = present or dict(wanted)
    return Snapshot(config_dir, mods, sks, rls, ctxs, wanted, present)


def args_ns(names=(), config_dir=None, json=False):
    return argparse.Namespace(names=list(names), config_dir=config_dir, json=json)


class CatalogueTest(unittest.TestCase):
    """Chargement du catalogue et métadonnées."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.file = make_profiles_file(self.root / "profiles.yaml")

    def tearDown(self):
        self._tmp.cleanup()

    def test_chargement_depuis_le_fichier(self):
        profiles = pc.load_profiles(self.file)
        self.assertEqual(sorted(profiles), ["dev", "prep"])

    def test_chargement_depuis_le_repertoire(self):
        profiles = pc.load_profiles(self.root)
        self.assertEqual(sorted(profiles), ["dev", "prep"])

    def test_metadonnees(self):
        profiles = pc.load_profiles(self.file)
        self.assertEqual(profiles["prep"].description, "Préparation")
        self.assertFalse(profiles["prep"].is_default)
        self.assertTrue(profiles["dev"].is_default)  # `default: true`
        self.assertEqual(profiles["dev"].type, "socle")

    def test_hide_tools(self):
        # Outils de confort masqués par profil (permissions de session) :
        # motifs passés tels quels, jamais des nœuds de graphe.
        make_profiles_file(self.root / "outils.yaml", """\
profiles:
  avec:
    description: "Avec masques"
    hide_tools:
      - generate_image
      - opencode_worktree_*
    includes:
      rules:
        - contexte
  sans:
    description: "Sans cle"
""")
        profiles = pc.load_profiles(self.root / "outils.yaml")
        self.assertEqual(profiles["avec"].hide_tools,
                         ["generate_image", "opencode_worktree_*"])
        self.assertEqual(profiles["sans"].hide_tools, [])
        self.assertEqual(profiles["avec"].nodes(), {("rule", "contexte")})

    def test_hide_tools_type_invalide(self):
        make_profiles_file(self.root / "mauvais.yaml",
                           'profiles:\n  x:\n    description: "X"\n'
                           "    hide_tools: generate_image\n")
        with self.assertRaises(SourceError):
            pc.load_profiles(self.root / "mauvais.yaml")

    def test_includes_normalises(self):
        profiles = pc.load_profiles(self.file)
        self.assertEqual(profiles["prep"].includes,
                         {"modules": [], "skills": ["demarrer"],
                          "rules": ["contexte"], "settings": []})
        self.assertEqual(profiles["dev"].includes["modules"], ["runner"])

    def test_nodes(self):
        profiles = pc.load_profiles(self.file)
        self.assertEqual(profiles["prep"].nodes(),
                         {("skill", "demarrer"), ("rule", "contexte")})

    def test_includes_cle_inconnue(self):
        make_profiles_file(self.root / "autre.yaml",
                           "profiles:\n  x:\n    includes:\n      trucs:\n        - a\n")
        with self.assertRaises(SourceError):
            pc.load_profiles(self.root / "autre.yaml")

    def test_includes_non_mapping(self):
        make_profiles_file(self.root / "autre.yaml",
                           "profiles:\n  x:\n    includes:\n      - a\n")
        with self.assertRaises(SourceError):
            pc.load_profiles(self.root / "autre.yaml")

    def test_nom_duplique_entre_sources(self):
        sources = [("generique", self.file),
                   ("entreprise", make_profiles_file(self.root / "ent" / "profiles.yaml"))]
        with self.assertRaises(SourceError):
            pc.load_profiles(sources)

    def test_sources_multiples(self):
        make_profiles_file(self.root / "ent" / "profiles.yaml",
                           "profiles:\n  ent:\n    description: Entreprise\n")
        sources = [("generique", self.file),
                   ("entreprise", self.root / "ent" / "profiles.yaml")]
        profiles = pc.load_profiles(sources)
        self.assertEqual(sorted(profiles), ["dev", "ent", "prep"])
        self.assertEqual(profiles["ent"].source, "entreprise")

    def test_fichier_absent_ignore(self):
        self.assertEqual(pc.load_profiles(self.root / "inexistant.yaml"), {})

    def test_sans_profil(self):
        make_profiles_file(self.root / "vide.yaml", "profiles:\n")
        self.assertEqual(pc.load_profiles(self.root / "vide.yaml"), {})


class ManifestTest(unittest.TestCase):
    """Manifeste et état de disponibilité."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self._tmp.name)
        self.profiles = pc.load_profiles(
            make_profiles_file(self.config_dir / "catalogue" / "profiles.yaml"))

    def tearDown(self):
        self._tmp.cleanup()

    def test_sans_manifeste_tous_disponibles(self):
        self.assertIsNone(pc.read_manifest(self.config_dir))
        self.assertEqual(pc.effective_state(self.config_dir, self.profiles),
                         {"prep", "dev"})

    def test_round_trip_manifeste(self):
        pc.write_manifest(self.config_dir, ["prep"], ["dev"])
        self.assertEqual(pc.read_manifest(self.config_dir), (["prep"], ["dev"]))

    def test_socle_toujours_disponible(self):
        pc.write_manifest(self.config_dir, [], [])
        self.assertEqual(pc.effective_state(self.config_dir, self.profiles), {"dev"})

    def test_desactivation_explicite_stable(self):
        pc.write_manifest(self.config_dir, [], ["dev"])
        self.assertEqual(pc.effective_state(self.config_dir, self.profiles), set())

    def test_split_state(self):
        # enabled = optionnels actifs ; disabled = socle retiré.
        self.assertEqual(pc.split_state(self.profiles, {"prep", "dev"}),
                         (["prep"], []))
        self.assertEqual(pc.split_state(self.profiles, {"prep"}),
                         (["prep"], ["dev"]))


class CapabilitiesTest(unittest.TestCase):
    """Compétences demandées par un profil (`includes.capabilities`)."""

    PROFILES = (
        "profiles:\n"
        "  forge:\n"
        "    description: Une forge.\n"
        "    includes:\n"
        "      capabilities:\n"
        "        - forge\n"
        "  mixte:\n"
        "    description: Compétence et module nommé.\n"
        "    includes:\n"
        "      capabilities:\n"
        "        - mailer\n"
        "      modules:\n"
        "        - gitlab\n"
        "  revue:\n"
        "    description: Une règle qui exige un mailer.\n"
        "    includes:\n"
        "      rules:\n"
        "        - revue\n"
    )

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.profiles = pc.load_profiles(
            make_profiles_file(self.root / "profiles.yaml", self.PROFILES))

    def tearDown(self):
        self._tmp.cleanup()

    def test_includes_capabilities_parse(self):
        prof = self.profiles["forge"]
        self.assertEqual(prof.capability_includes, ["forge"])
        self.assertEqual(prof.nodes(), set())
        self.assertIn("compétence forge", prof.fmt_includes())

    def test_fournisseur_actif_porte_la_charge(self):
        snap = make_snap(None, modules=[Device("gitlab", capabilities=["forge"])])
        status = pc.profile_status(snap, self.profiles["forge"])
        self.assertIn(("module", "gitlab"), status["closure"])
        self.assertEqual(status["capabilities"]["forge"]["resolved"], ["gitlab"])
        self.assertEqual(status["inactive"], [])

    def test_candidat_unique_retenu_non_actif(self):
        snap = make_snap(
            self.root / "config",
            modules=[Device("gitlab", capabilities=["forge"])],
            wanted={"module": set(), "skill": set(), "rule": set(),
                    "settings": set()})
        status = pc.profile_status(snap, self.profiles["forge"])
        self.assertIn(("module", "gitlab"), status["closure"])
        self.assertEqual(status["inactive"], ["gitlab"])

    def test_plusieurs_candidats_jamais_devine(self):
        snap = make_snap(
            None,
            modules=[Device("gitlab", capabilities=["forge"]),
                     Device("github", capabilities=["forge"])],
            wanted={"module": set(), "skill": set(), "rule": set(),
                    "settings": set()})
        status = pc.profile_status(snap, self.profiles["forge"])
        self.assertEqual(status["closure"], set())
        self.assertTrue(any("fournisseur à choisir" in n
                            and "github" in n and "gitlab" in n
                            for n in status["notes"]))

    def test_aucun_fournisseur(self):
        status = pc.profile_status(make_snap(None), self.profiles["forge"])
        self.assertTrue(any("aucun fournisseur au catalogue" in n
                            for n in status["notes"]))

    def test_module_nomme_direct_signale_a_migrer(self):
        status = pc.profile_status(make_snap(None), self.profiles["mixte"])
        self.assertTrue(any("à migrer" in n and "gitlab" in n
                            for n in status["notes"]))

    def test_en_attente_competence_sur_la_fermeture(self):
        # Une règle de la closure qui exige une compétence non couverte
        # est « en attente », comme pour une dépendance de module.
        snap = make_snap(
            None, rules=[Device("revue", depends_capabilities=["mailer"])])
        status = pc.profile_status(snap, self.profiles["revue"])
        self.assertEqual(status["pending"][("rule", "revue")],
                         ["compétence mailer"])


class StatusTest(unittest.TestCase):
    """Fermeture de dépendances, inconnus, en attente."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.profiles = pc.load_profiles(
            make_profiles_file(self.root / "profiles.yaml"))

    def tearDown(self):
        self._tmp.cleanup()

    def test_fermeture_transitive(self):
        snap = make_snap(
            None,
            skills=[Device("demarrer", depends(skills=["socle"])),
                    Device("socle")],
            rules=[Device("contexte", depends(modules=["runner"])),
                   Device("commits")],
            modules=[Device("runner")],
        )
        status = pc.profile_status(snap, self.profiles["prep"])
        # charge demarrer + contexte ; tire skill socle + module runner.
        self.assertEqual(status["closure"],
                         {("skill", "demarrer"), ("skill", "socle"),
                          ("rule", "contexte"), ("module", "runner")})
        self.assertEqual(status["unknown"], [])
        self.assertEqual(status["pending"], {})
        self.assertEqual(status["inactive"], [])  # pas de projet : rien signalé

    def test_includes_inconnu(self):
        snap = make_snap(None, skills=[Device("autre")])
        status = pc.profile_status(snap, self.profiles["prep"])
        self.assertEqual(status["unknown"],
                         [("rule", "contexte"), ("skill", "demarrer")])

    def test_en_attente_dependance_hors_catalogue(self):
        # contexte tire module runner (connu) ; demarrer tire skill manquant,
        # lui-même dépendant d'un module hors catalogue : « en attente ».
        snap = make_snap(
            None,
            skills=[Device("demarrer", depends(skills=["manquant"])),
                    Device("manquant", depends(modules=["fantome"]))],
            rules=[Device("contexte")],
            modules=[Device("runner")],
        )
        status = pc.profile_status(snap, self.profiles["prep"])
        self.assertEqual(status["pending"].get(("skill", "manquant")),
                         ["module fantome"])

    def test_dependance_hors_catalogue_satisfaite_par_le_projet(self):
        # skill perso actif hors catalogue : la dépendance compte satisfaite.
        snap = make_snap(
            None,
            skills=[Device("demarrer", depends(modules=["fantome"]))],
            modules=[Device("runner")],
            present={"module": {"runner", "fantome"}, "skill": set(),
                     "rule": set(), "settings": set()},
        )
        status = pc.profile_status(snap, self.profiles["prep"])
        self.assertEqual(status["pending"], {})

    def test_module_non_actif_dans_le_projet(self):
        snap = make_snap(
            self.root / "config",
            modules=[Device("runner")],
            skills=[Device("demarrer")],
            rules=[Device("contexte", depends(modules=["runner"]))],
            present={"module": set(), "skill": {"demarrer"},
                     "rule": {"contexte"}, "settings": set()},
        )
        status = pc.profile_status(snap, self.profiles["prep"])
        self.assertEqual(status["inactive"], ["runner"])


class CommandTest(unittest.TestCase):
    """Commandes list / info / enable / disable."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self._tmp.name)
        self.profiles = pc.load_profiles(
            make_profiles_file(self.config_dir / "catalogue" / "profiles.yaml"))

    def tearDown(self):
        self._tmp.cleanup()

    def test_list_sans_projet(self):
        payload = pc.cmd_list(args_ns(), make_snap(None), self.profiles)
        self.assertEqual(len(payload["rows"]), 2)
        self.assertEqual(payload["active"], [])
        self.assertTrue(any("pas de projet" in l for l in payload["lines"]))

    def test_list_avec_projet(self):
        snap = make_snap(self.config_dir)
        payload = pc.cmd_list(args_ns(config_dir=self.config_dir), snap, self.profiles)
        self.assertEqual(payload["active"], ["dev", "prep"])
        self.assertTrue(any("tous disponibles" in l for l in payload["lines"]))

    def test_info(self):
        snap = make_snap(None, skills=[Device("demarrer")],
                         rules=[Device("contexte")])
        payload = pc.cmd_info(args_ns(names=["prep"]), snap, self.profiles)
        text = "\n".join(payload["lines"])
        self.assertIn("Profil : prep", text)
        self.assertIn("skill demarrer", text)
        self.assertEqual(payload["unknown"], [])

    def test_info_profil_inconnu(self):
        with self.assertRaises(SystemExit):
            pc.cmd_info(args_ns(names=["inconnu"]), make_snap(None), self.profiles)

    def test_enable_ecrit_le_manifeste(self):
        snap = make_snap(self.config_dir)
        payload = pc.cmd_enable(args_ns(names=["prep"], config_dir=self.config_dir),
                                snap, self.profiles)
        # enabled = optionnels actifs ; dev (socle) actif n'est pas dans disabled.
        self.assertEqual(pc.read_manifest(self.config_dir), (["prep"], []))
        self.assertEqual(payload["active"], ["dev", "prep"])

    def test_disable_socle_stable(self):
        snap = make_snap(self.config_dir)
        pc.cmd_disable(args_ns(names=["dev"], config_dir=self.config_dir),
                       snap, self.profiles)
        # Le socle est retiré explicitement : désactivation stable.
        self.assertEqual(pc.read_manifest(self.config_dir), (["prep"], ["dev"]))
        self.assertEqual(pc.effective_state(self.config_dir, self.profiles),
                         {"prep"})

    def test_nom_requis(self):
        with self.assertRaises(SystemExit):
            pc.cmd_enable(args_ns(config_dir=self.config_dir),
                          make_snap(self.config_dir), self.profiles)

    def test_nom_inconnu(self):
        with self.assertRaises(SystemExit):
            pc.cmd_enable(args_ns(names=["inconnu"], config_dir=self.config_dir),
                          make_snap(self.config_dir), self.profiles)


class SyncDataTest(unittest.TestCase):
    """Données installées du plugin profiles (data.json)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.config_dir = self.root / "config"
        self.config_dir.mkdir()
        self.profiles = pc.load_profiles(
            make_profiles_file(self.root / "profiles.yaml"))
        self.plugins_dir = self.root / "plugins"
        (self.plugins_dir / "profiles").mkdir(parents=True)
        (self.plugins_dir / "profiles" / "index.ts").write_text("x")
        self._real = plugin_config.PLUGINS_DIR
        plugin_config.PLUGINS_DIR = self.plugins_dir
        self.addCleanup(setattr, plugin_config, "PLUGINS_DIR", self._real)
        self.snap = make_snap(
            self.config_dir,
            modules=[Device("runner")],
            skills=[Device("demarrer")],
            rules=[Device("contexte", depends(modules=["runner"]))],
        )

    def test_payload_fermeture_et_servers(self):
        runner = self.snap.modules["runner"]
        runner.servers = {"srv": {"type": "local", "command": ["true"]}}
        payload = profile_sync.profile_payload(self.profiles, self.snap)
        closure = payload["profiles"]["prep"]["closure"]
        self.assertIn({"kind": "skill", "name": "demarrer"}, closure)
        self.assertIn({"kind": "module", "name": "runner"}, closure)  # tiré
        self.assertEqual(payload["servers"], {"srv": "runner"})
        self.assertTrue(payload["profiles"]["prep"]["available"])

    def test_payload_bundle_et_guidance(self):
        # Une règle `bundle: true` est déjà livrée par `instructions` :
        # le plugin doit la connaître pour ne pas la ré-injecter. Un
        # module portant un `guide-mcp.md` expose son condensé, qui
        # remplace la présentation du serveur.
        runner = self.snap.modules["runner"]
        runner.servers = {"srv": {"type": "local", "command": ["true"]}}
        mod_dir = self.root / "module-runner"
        mod_dir.mkdir()
        (mod_dir / "guide-mcp.md").write_text("# Condensé\n\nle guide court\n")
        runner.dir = mod_dir
        self.snap.rules["contexte"].bundle = True
        payload = profile_sync.profile_payload(self.profiles, self.snap)
        self.assertEqual(payload["bundle"], ["contexte"])
        self.assertEqual(payload["guidance"], {"srv": "# Condensé\n\nle guide court"})

    def test_payload_sans_guide_pas_de_guidance(self):
        runner = self.snap.modules["runner"]
        runner.servers = {"srv": {"type": "local", "command": ["true"]}}
        payload = profile_sync.profile_payload(self.profiles, self.snap)
        self.assertEqual(payload["guidance"], {})

    def test_payload_guide_vide_supprime_la_presentation(self):
        # Convention `guide-mcp.md` : un fichier réduit à du frontmatter
        # supprime la présentation du serveur — l'entrée vide est portée
        # par le data.json, le plugin sait quoi en faire.
        runner = self.snap.modules["runner"]
        runner.servers = {"srv": {"type": "local", "command": ["true"]}}
        mod_dir = self.root / "module-runner"
        mod_dir.mkdir()
        (mod_dir / "guide-mcp.md").write_text(
            '---\ndescription: "Présentation supprimée"\n---\n'
        )
        runner.dir = mod_dir
        payload = profile_sync.profile_payload(self.profiles, self.snap)
        self.assertEqual(payload["guidance"], {"srv": ""})

    def test_sync_data_ignore_sans_plugin_installe(self):
        dest = profile_sync.sync_data(self.config_dir, self.profiles, self.snap)
        self.assertFalse(dest.exists())

    def test_install_copie_puis_ecrit_les_donnees(self):
        dest = profile_sync.install(self.config_dir, self.profiles, self.snap)
        self.assertTrue((self.config_dir / "plugins" / "profiles" / "index.ts").is_file())
        self.assertTrue(dest.is_file())
        data = dest.read_text()
        self.assertIn('"dev"', data)
        self.assertIn('"closure"', data)

    def test_disponibilite_suit_le_manifeste(self):
        profile_sync.install(self.config_dir, self.profiles, self.snap)
        pc.write_manifest(self.config_dir, ["prep"], ["dev"])
        dest = profile_sync.sync_data(self.config_dir, self.profiles, self.snap)
        import json

        data = json.loads(dest.read_text())
        self.assertTrue(data["profiles"]["prep"]["available"])
        self.assertFalse(data["profiles"]["dev"]["available"])  # socle retiré


class PayloadTest(unittest.TestCase):
    """La charge du plugin (data/) porte les textes des assets."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.config_dir = self.root / "config"
        self.config_dir.mkdir()
        self.plugins_dir = self.root / "plugins"
        (self.plugins_dir / "profiles").mkdir(parents=True)
        self._real = plugin_config.PLUGINS_DIR
        plugin_config.PLUGINS_DIR = self.plugins_dir
        self.addCleanup(setattr, plugin_config, "PLUGINS_DIR", self._real)

        from rule_config import load_rules
        from skill_config import load_skills
        from tests.test_rule_config import make_rule

        rules_dir = self.root / "rules"
        rules_dir.mkdir()
        make_rule(rules_dir, "commits", default=True)
        make_rule(rules_dir, "veto", default=True)
        skills_dir = self.root / "skills"
        (skills_dir / "outil").mkdir(parents=True)
        (skills_dir / "outil" / "SKILL.md").write_text(
            "---\ndescription: d\n---\n# outil\n", encoding="utf-8")
        # Veto : `veto` est exclu de l'état -> pas livré.
        wanted = {"module": set(), "skill": {"outil"},
                  "rule": {"commits"}, "settings": set()}
        self.snap = Snapshot(self.config_dir, {},
                             load_skills(skills_dir), load_rules(rules_dir),
                             {}, wanted, dict(wanted))

    def test_textes_dans_la_charge_sans_frontmatter(self):
        profile_sync.install(self.config_dir, {}, self.snap)
        rule = self.config_dir / "plugins" / "profiles" / "data" / "rules" / "commits.md"
        self.assertIn("Corps de la règle.", rule.read_text())
        self.assertNotIn("description:", rule.read_text())  # frontmatter retiré
        skill = (self.config_dir / "plugins" / "profiles" / "data"
                 / "skills" / "outil" / "SKILL.md")
        self.assertTrue(skill.is_file())

    def test_veto_d_un_asset_desactive(self):
        # `veto` existe au catalogue mais est hors état : non livré.
        profile_sync.install(self.config_dir, {}, self.snap)
        self.assertFalse(
            (self.config_dir / "plugins" / "profiles" / "data" / "rules" / "veto.md").exists())


if __name__ == "__main__":
    unittest.main()
