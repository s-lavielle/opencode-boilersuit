#!/usr/bin/env python3
"""Tests du catalogue de fragments et de l'assemblage du schéma.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_settings_fragments.py

Le test d'équivalence assemble TOUS les fragments du catalogue et
compare au schéma de référence `config/project-settings.schema.json` :
découper en fragments ne doit rien changer à la validation tant que tous
sont actifs. Seul l'ordre des listes x-required / x-recommended est
normalisé (il suit l'ordre d'assemblage des fragments).
"""

import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import project_settings as pc  # noqa: E402
from common.sources import SourceError  # noqa: E402
from project_settings import assembly, catalog  # noqa: E402

HAS_JSONSCHEMA = importlib.util.find_spec("jsonschema") is not None

REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
REAL_SCHEMA = os.path.join(REPO_ROOT, "config", "project-settings.schema.json")
REAL_EXAMPLE = os.path.join(
    REPO_ROOT, "config", "project-settings.example.yaml"
)

FRAGMENT_NAMES = [
    "app-container",
    "entities",
    "environments",
    "exchange-dir",
    "git-base",
    "git-branches",
    "git-tags",
    "github-base",
    "people",
    "people-entity",
    "people-git-user",
    "project",
    "tests-e2e",
]


def make_fragment(root: Path, name: str, schema: dict,
                  meta: str = "") -> catalog.Fragment:
    """Fragment synthétique : schema.json (+ fragment.yaml si fourni)."""
    directory = root / name
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "schema.json").write_text(json.dumps(schema))
    if meta:
        (directory / "fragment.yaml").write_text(meta)
    return catalog.Fragment(root, name)


def normalize(schema: dict) -> dict:
    """Copie avec listes de présence triées : leur ordre suit l'ordre
    d'assemblage des fragments, seul le contenu doit être identique."""
    out = dict(schema)
    for key in ("x-required", "x-recommended"):
        out[key] = sorted(out.get(key) or [])
    return out


class CatalogTest(unittest.TestCase):
    def test_catalogue_complet(self):
        fragments = catalog.load_fragments()
        self.assertEqual(sorted(fragments), FRAGMENT_NAMES)
        for fragment in fragments.values():
            self.assertEqual(fragment.source, "generique")

    def test_socle_et_dependances(self):
        fragments = catalog.load_fragments()
        socle = {n for n, f in fragments.items() if f.is_default}
        # app-container est du socle : le conteneur applicatif concerne
        # tout projet géré, sans activation par projet.
        # entities et people-entity sont du socle : comme people,
        # l'identification des intervenants (et de leur entité) concerne
        # tout projet.
        self.assertEqual(socle, {"project", "environments", "people",
                                 "entities", "people-entity",
                                 "app-container"})
        # git-tags est un vocabulaire de board indépendant de la forge :
        # ni git-base (GitLab) ni github-base (GitHub) n'en dépendent.
        self.assertEqual(fragments["git-tags"].settings, [])
        self.assertEqual(fragments["github-base"].settings, [])
        self.assertEqual(
            fragments["people-git-user"].settings, ["people", "git-base"])
        self.assertEqual(
            fragments["people-entity"].settings, ["people", "entities"])
        self.assertEqual(fragments["tests-e2e"].settings, ["environments"])
        self.assertEqual(fragments["project"].settings, [])

    def test_default_normalise(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertTrue(
                make_fragment(root, "a", {}, "default: true\n").is_default)
            self.assertFalse(
                make_fragment(root, "b", {}, "default: false\n").is_default)
            self.assertFalse(
                make_fragment(root, "c", {}).is_default)

    def test_schema_json_manquant_ignore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sans-schema").mkdir()
            (root / "sans-schema" / "fragment.yaml").write_text("id: sans-schema\n")
            self.assertEqual(catalog.load_fragments(root), {})

    def test_schema_json_invalide(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "casse"
            directory.mkdir()
            (directory / "schema.json").write_text("{pas du json")
            with self.assertRaises(catalog.FragmentError):
                catalog.load_fragments(root)

    def test_nom_duplique_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_fragment(root / "generique", "a", {})
            make_fragment(root / "entreprise", "a", {})
            with self.assertRaises(SourceError):
                catalog.load_fragments([
                    ("generique", root / "generique"),
                    ("entreprise", root / "entreprise"),
                ])


class AssembleTest(unittest.TestCase):
    def test_equivalence_schema_reference(self):
        """Tous les fragments assemblés ≡ schéma de référence.

        Ce test est la garantie de la migration : découper le schéma
        monolithique en fragments ne change pas la validation.
        """
        assembled = assembly.assemble(catalog.load_fragments())
        with open(REAL_SCHEMA, encoding="utf-8") as handle:
            reference = json.load(handle)
        self.assertEqual(normalize(assembled), normalize(reference))

    def test_fragment_extension(self):
        """people-git-user enrichit people sans répéter sa structure."""
        fragments = catalog.load_fragments()
        schema = assembly.assemble({
            "people": fragments["people"],
            "people-git-user": fragments["people-git-user"],
        })
        items = schema["properties"]["people"]["items"]
        self.assertEqual(items["required"], ["name"])
        self.assertIn("name", items["properties"])
        self.assertIn("gitlab_username", items["properties"])

    def test_entities_rattachement(self):
        """Modèle des intervenants : deux listes plates et un lien par nom.

        Ce test protège le choix de modélisation « entités intervenantes »
        (2026-12-01) : pas de graphe de relations dédié — les liens entre
        entités se lisent dans le champ `role` (texte court nommant les
        autres entités), et le rattachement d'un intervenant à une entité
        (`people[].entity`) est un simple nom, jamais vérifié
        mécaniquement.
        """
        fragments = catalog.load_fragments()
        schema = assembly.assemble({
            "people": fragments["people"],
            "people-entity": fragments["people-entity"],
            "entities": fragments["entities"],
        })
        entity = schema["properties"]["people"]["items"][
            "properties"]["entity"]
        self.assertEqual(entity["type"], ["string", "null"])
        items = schema["properties"]["entities"]["items"]
        self.assertEqual(items["required"], ["name"])
        self.assertEqual(set(items["properties"]), {"name", "role"})

    def test_arbre_partiel(self):
        """Une extension seule matérialise les nœuds intermédiaires."""
        fragments = catalog.load_fragments()
        schema = assembly.assemble(
            {"people-git-user": fragments["people-git-user"]})
        node = schema["properties"]["people"]["items"][
            "properties"]["gitlab_username"]
        self.assertEqual(node["type"], ["string", "null"])

    def test_required_union(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f1 = make_fragment(root, "a", {"properties": {"people": {
                "items": {"required": ["name"]}}}})
            f2 = make_fragment(root, "b", {"properties": {"people": {
                "items": {"required": ["email"]}}}})
            schema = assembly.assemble({"a": f1, "b": f2})
            self.assertEqual(
                schema["properties"]["people"]["items"]["required"],
                ["name", "email"])

    def test_conflit_valeur(self):
        """Deux fragments contradictoires sur un même mot-clé = erreur."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f1 = make_fragment(root, "a", {"properties": {"people": {
                "type": ["array", "null"]}}})
            f2 = make_fragment(root, "b", {"properties": {"people": {
                "type": ["object", "null"]}}})
            with self.assertRaises(assembly.AssemblyError) as ctx:
                assembly.assemble({"a": f1, "b": f2})
            self.assertIn("properties.people.type", str(ctx.exception))

    def test_listes_presence_concat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f1 = make_fragment(root, "a", {
                "x-required": ["project.name"],
                "x-recommended": ["people"]})
            f2 = make_fragment(root, "b", {
                "x-required": ["project.name", "urls.local"]})
            schema = assembly.assemble({"a": f1, "b": f2})
            self.assertEqual(schema["x-required"], ["project.name", "urls.local"])
            self.assertEqual(schema["x-recommended"], ["people"])

    def test_tests_e2e_optionnel(self):
        """tests.e2e reste optionnel et son emplacement est un enum fermé.

        Ce test protège deux choix de conception du harnais e2e-playwright :
        le harnais n'est jamais exigé des projets (absent des listes de
        présence), et `location` n'accepte que les deux emplacements
        prévus — separate-repo (hors dépôt principal) et in-repo.
        """
        schema = assembly.assemble(catalog.load_fragments())
        self.assertNotIn("tests.e2e", schema.get("x-required") or [])
        self.assertNotIn("tests.e2e", schema.get("x-recommended") or [])
        location = schema["properties"]["tests"]["properties"]["e2e"][
            "properties"]["location"]
        self.assertEqual(location["enum"], ["separate-repo", "in-repo"])


class StateTest(unittest.TestCase):
    """État des settings : (socle ∪ fermeture ∪ enabled) − disabled."""

    def test_sans_manifeste_derive(self):
        """Sans manifeste, l'état suit les actifs — plus « tout actif ».

        Non-régression (refonte-stgs, 2026-11-23) : « tout actif »
        réclamait `repository.github.url` sur les projets sans module
        GitHub, dès lors qu'aucun manifeste n'avait été écrit. La
        dérivation ne demande que les données des outils réellement actifs.
        """
        fragments = catalog.load_fragments()
        socle = pc.socle_names(fragments)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(pc.effective_state(Path(tmp), fragments), socle)
            self.assertEqual(
                pc.effective_state(Path(tmp), fragments, {"git-base"}),
                socle | {"git-base"})
        self.assertEqual(pc.effective_state(None, fragments), socle)

    def test_manifeste(self):
        fragments = catalog.load_fragments()
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            pc.write_manifest(config_dir, ["git-tags"], ["people"])
            self.assertEqual(pc.read_manifest(config_dir),
                             (["git-tags"], ["people"]))
            active = pc.effective_state(config_dir, fragments)
            self.assertIn("project", active)      # socle conservé
            self.assertIn("git-tags", active)     # optionnel activé
            self.assertNotIn("people", active)    # socle retiré
            self.assertNotIn("git-base", active)  # non listé

    def test_split_state(self):
        """Le manifeste ne porte que les écarts : socle listé + ajouts."""
        fragments = catalog.load_fragments()
        socle = pc.socle_names(fragments)
        enabled, disabled = pc.split_state(fragments, socle | {"git-base"})
        self.assertEqual(enabled, sorted(socle | {"git-base"}))
        self.assertEqual(disabled, [])
        enabled, disabled = pc.split_state(fragments, socle - {"people"})
        self.assertEqual(disabled, ["people"])

    def test_generate_manifeste_initial(self):
        """Le manifeste est généré systématiquement, socle seul.

        Spécification (2026-11-23) : à l'ajout d'un projet, le manifeste
        ne contient que les fragments de socle (`default: true`) — la
        dérivation fait le reste, jamais figée dans le manifeste.
        Idempotent : une seconde génération ne touche pas au fichier.
        """
        fragments = catalog.load_fragments()
        socle = pc.socle_names(fragments)
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            self.assertTrue(pc.generate_manifest(config_dir, fragments))
            self.assertEqual(pc.read_manifest(config_dir),
                             (sorted(socle), []))
            # Idempotence + non-écrasement d'un manifeste existant.
            self.assertFalse(pc.generate_manifest(config_dir, fragments))
            pc.write_manifest(config_dir, ["git-base"], [])
            self.assertFalse(pc.generate_manifest(config_dir, fragments))
            self.assertEqual(pc.read_manifest(config_dir),
                             (["git-base"], []))


class ToleranceTest(unittest.TestCase):
    """Sections des fragments inactifs : tolérées, non validées."""

    def test_squelette_sans_contrainte(self):
        fragments = catalog.load_fragments()
        schema = assembly.assemble({}, {"git-base": fragments["git-base"]})
        url = schema["properties"]["repository"]["properties"][
            "gitlab"]["properties"]["url"]
        self.assertEqual(url, {})  # aucun type, aucun format
        self.assertEqual(schema.get("x-required"), [])  # rien n'est exigé

    def test_section_partagee(self):
        """conventions reste validée par git-branches, exchange_dir toléré."""
        fragments = catalog.load_fragments()
        schema = assembly.assemble(
            {"git-branches": fragments["git-branches"]},
            {"exchange-dir": fragments["exchange-dir"]})
        conv = schema["properties"]["conventions"]
        self.assertEqual(conv["type"], ["object", "null"])
        self.assertEqual(
            conv["properties"]["default_branch"]["type"], ["string", "null"])
        self.assertEqual(conv["properties"]["exchange_dir"], {})

    def test_path_present_traverse_listes(self):
        self.assertTrue(pc.path_present(
            {"people": [{"name": "A"}, {"name": "B"}]}, "people.name"))
        self.assertFalse(pc.path_present(
            {"people": [{"role": "x"}]}, "people.name"))

    def test_avertissement_fragment_inactif(self):
        fragments = catalog.load_fragments()
        context = {"tickets": {"labels": [
            {"name": "To test", "description": "À tester"}]}}
        warnings = pc.inactive_warnings(
            context, {"git-tags": fragments["git-tags"]}, fragments)
        # Chemin le plus externe détenu seul par le fragment.
        self.assertEqual([p for p, _ in warnings], ["tickets"])
        self.assertEqual(pc.inactive_warnings(context, {}, fragments), [])
        self.assertEqual(
            pc.inactive_warnings({}, {"git-tags": fragments["git-tags"]},
                                 fragments), [])

    def test_avertissement_chemin_exclusif(self):
        """people partagé : seul people.gitlab_username est sondé."""
        fragments = catalog.load_fragments()
        context = {"people": [{"name": "A", "gitlab_username": "a"}]}
        warnings = pc.inactive_warnings(
            context, {"people-git-user": fragments["people-git-user"]},
            fragments)
        self.assertEqual([p for p, _ in warnings], ["people.gitlab_username"])


@unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema requis")
class CliFragmentsTest(unittest.TestCase):
    """Validation en mode fragments (sans --schema)."""

    CONTEXT = (
        "project:\n"
        "  name: \"Demo\"\n"
        "urls:\n"
        "  local: \"http://localhost\"\n"
        "  staging: \"http://recette\"\n"
        "  production: \"http://prod\"\n"
    )

    def run_cli(self, context_text, manifest=None):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            config_dir = base / "config"
            config_dir.mkdir()
            for family in ("modules", "skills", "rules"):
                (base / family).mkdir()
            if manifest is not None:
                pc.write_manifest(config_dir, *manifest)
            context_path = base / "project-settings.yaml"
            context_path.write_text(context_text)
            status_path = base / "project-settings.status"
            with redirect_stdout(io.StringIO()):
                code = pc.main([
                    "--settings", str(context_path),
                    "--config-dir", str(config_dir),
                    # Catalogues voisins vides : la dérivation reste
                    # maîtrisée par le manifeste du test.
                    "--modules-dir", str(base / "modules"),
                    "--skills-dir", str(base / "skills"),
                    "--rules-dir", str(base / "rules"),
                    "--status-file", str(status_path),
                    "--summary",
                ])
            status = status_path.read_text()
        return code, status

    def test_x_required_conditionne_au_fragment(self):
        """repository.gitlab.url n'est exigé que si git-base est actif."""
        context = self.CONTEXT + (
            "repository:\n"
            "  gitlab:\n"
            "    url: \"https://gitlab.example/demo\"\n"
        )
        # git-base retiré : section tolérée, rien d'exigé -> complet.
        code, status = self.run_cli(context, manifest=([], ["git-base"]))
        self.assertEqual(code, 0)
        self.assertIn("warnings=repository", status)
        self.assertNotIn("git-base", status.split("fragments=")[1].split("\n")[0])
        # Sans manifeste : état dérivé — aucun actif ne tire git-base,
        # donc repository.gitlab.url n'est PAS exigé (non-régression
        # refonte-stgs : l'ancien « tous actifs » l'exigeait à tort).
        code, status = self.run_cli(self.CONTEXT)
        self.assertEqual(code, 0)
        self.assertNotIn("missing_required=repository", status)
        # git-base activé explicitement : la donnée devient exigée.
        code, status = self.run_cli(self.CONTEXT, manifest=(["git-base"], []))
        self.assertEqual(code, 1)
        self.assertIn("missing_required=repository.gitlab.url", status)

    def test_violation_tolee_si_fragment_inactif(self):
        """Un type faux dans une section inactive n'est pas une violation."""
        context = self.CONTEXT + (
            "tickets:\n"
            "  labels: \"pas une liste\"\n"
        )
        code, _ = self.run_cli(context, manifest=([], ["git-base"]))
        self.assertEqual(code, 0)  # git-tags inactif : toléré
        code, _ = self.run_cli(context, manifest=(["git-tags"], []))
        self.assertEqual(code, 3)  # git-tags actif : invalide


@unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema requis")
class ValidationParityTest(unittest.TestCase):
    def test_exemple_valide_de_meme(self):
        """L'exemple produit les mêmes résultats avec le schéma assemblé
        qu'avec le schéma de référence (violations et présences)."""
        context = pc.load_yaml_file(REAL_EXAMPLE)
        assembled = assembly.assemble(catalog.load_fragments())
        reference, req_ref, rec_ref = pc.load_schema(REAL_SCHEMA)
        self.assertEqual(
            pc.check_schema(context, assembled),
            pc.check_schema(context, reference))
        for key in ("x-required", "x-recommended"):
            req = assembled[key]
            ref = req_ref if key == "x-required" else rec_ref
            self.assertEqual(
                sorted(pc.check_paths(req, context)),
                sorted(pc.check_paths(ref, context)))


if __name__ == "__main__":
    unittest.main()
