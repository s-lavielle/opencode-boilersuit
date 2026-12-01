#!/usr/bin/env python3
"""Tests unaires de tools/project_settings/.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_project_settings.py

Les tests de validation (schéma JSON Schema) nécessitent la bibliothèque
`jsonschema` (pip install 'jsonschema[format]') et sont ignorés sinon ;
les tests du parseur YAML et de la présence restent sans dépendance.
"""

import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import project_settings as pc  # noqa: E402

HAS_JSONSCHEMA = importlib.util.find_spec("jsonschema") is not None

REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
REAL_SCHEMA = os.path.join(REPO_ROOT, "config", "project-settings.schema.json")
REAL_EXAMPLE = os.path.join(
    REPO_ROOT, "config", "project-settings.example.yaml"
)

# Schéma minimal de test du moteur : couvre les champs des fixtures et
# garde les mêmes extensions x-required / x-recommended que l'ancien
# schéma par chemins.
SCHEMA_JSON = json.dumps({
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "project": {
            "type": ["object", "null"],
            "additionalProperties": False,
            "properties": {
                "name": {"type": ["string", "null"]},
                "description": {"type": ["string", "null"]},
            },
        },
        "urls": {
            "type": ["object", "null"],
            "additionalProperties": False,
            "properties": {
                "local": {"type": ["string", "null"], "format": "uri"},
                "staging": {"type": ["string", "null"], "format": "uri"},
                "production": {"type": ["string", "null"], "format": "uri"},
            },
        },
        "repository": {
            "type": ["object", "null"],
            "additionalProperties": False,
            "properties": {
                "gitlab": {
                    "type": ["object", "null"],
                    "additionalProperties": False,
                    "properties": {
                        "url": {"type": ["string", "null"], "format": "uri"},
                        "project_id": {"type": ["string", "null"]},
                    },
                },
            },
        },
        "people": {
            "type": ["array", "null"],
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["name"],
                "properties": {
                    "name": {"type": "string"},
                    "role": {"type": ["string", "null"]},
                    "email": {"type": ["string", "null"], "format": "email"},
                    "gitlab_username": {"type": ["string", "null"]},
                },
            },
        },
        "conventions": {
            "type": ["object", "null"],
            "additionalProperties": False,
            "properties": {
                "default_branch": {"type": ["string", "null"]},
            },
        },
    },
    "x-required": [
        "project.name",
        "urls.local",
        "repository.gitlab.url",
    ],
    "x-recommended": [
        "project.description",
        "people",
    ],
})

COMPLETE_CONTEXT = """
project:
  name: "Selectour"
  description: "Refonte du site Selectour"

urls:
  local: "http://localhost:4755"
  staging: "https://staging.example.com"
  production: "https://www.example.com"

repository:
  gitlab:
    url: "https://gitlab.makina-corpus.net/group/selectour"
    project_id: "1234"

people:
  - name: "Jean Dupont"
    role: "Chef de projet"
    email: "jean@example.com"
    gitlab_username: "jdupont"
  - name: "Marie Martin"
    role: "Developpeuse"

conventions:
  default_branch: "main"
"""

# Contexte complet et conforme au schéma de référence réel.
REAL_CONTEXT = """
project:
  name: "Selectour"
  description: "Refonte du site Selectour"

urls:
  local: "http://localhost:4755"
  staging: "https://staging.example.com"
  production: "https://www.example.com"

repository:
  gitlab:
    url: "https://gitlab.makina-corpus.net/group/selectour"
    project_id: "1234"
  github:
    url: "https://github.com/example/selectour"
    repo: "example/selectour"

environments:
  local:
    description: "Poste de developpement"
  staging:
    description: "Recette client"

people:
  - name: "Jean Dupont"
    role: "Chef de projet"
    email: "jean@example.com"
    entity: "Selectour"
    gitlab_username: "jdupont"

entities:
  - name: "Selectour"
    role: "Client"
  - name: "Makina Corpus"
    role: "Prestataire de Selectour sur la refonte du site"

conventions:
  default_branch: "main"
  main_branches:
    - name: "main"
      description: "Branche de livraison stable"
  exchange_dir: "tmp"
"""


class YamlParserTest(unittest.TestCase):
    def parse(self, text):
        return pc.parse_yaml(text)

    def test_nested_mappings(self):
        data = self.parse("a:\n  b:\n    c: value\n")
        self.assertEqual(data, {"a": {"b": {"c": "value"}}})

    def test_sequence_of_mappings(self):
        data = self.parse("people:\n  - name: 'A'\n    role: X\n  - name: B\n")
        self.assertEqual(
            data["people"],
            [{"name": "A", "role": "X"}, {"name": "B"}],
        )

    def test_sequence_of_scalars(self):
        data = self.parse("items:\n  - one\n  - two\n")
        self.assertEqual(data["items"], ["one", "two"])

    def test_bare_dash_uses_next_block(self):
        data = self.parse("items:\n  -\n    name: X\n")
        self.assertEqual(data["items"], [{"name": "X"}])

    def test_comments_are_ignored(self):
        data = self.parse(
            "# entete\n"
            "key: value  # trailing\n"
            "other: 'avec # dedans'\n"
        )
        self.assertEqual(data, {"key": "value", "other": "avec # dedans"})

    def test_empty_value_is_null(self):
        data = self.parse("people:\n")
        self.assertIsNone(data["people"])

    def test_explicit_null(self):
        data = self.parse("key: null\nother: ~\n")
        self.assertEqual(data, {"key": None, "other": None})

    def test_quoted_values(self):
        data = self.parse('a: "x: y"\nb: \'p\'\n')
        self.assertEqual(data, {"a": "x: y", "b": "p"})

    def test_tab_indentation_rejected(self):
        with self.assertRaises(pc.YamlError):
            self.parse("a:\n\tb: 1\n")

    def test_duplicate_key_rejected(self):
        with self.assertRaises(pc.YamlError):
            self.parse("a: 1\na: 2\n")

    def test_flow_sequence_supported(self):
        """Séquences en ligne `[a, "b"]` : supportées depuis le catalogue host-commands.

        Extension volontaire du sous-ensemble (module host-runner) : les
        catalogues d'alias de commandes hôtes déclarent `argv: [...]` et
        `enum: [...]` en forme validée. Le mapping en ligne reste rejeté
        (test_flow_mapping_rejected) : sans lui, tout le reste du
        sous-ensemble est inchangé.
        """
        self.assertEqual(self.parse('a: [1, "b", c]\n'), {"a": ["1", "b", "c"]})
        self.assertEqual(self.parse("a: []\n"), {"a": []})

    def test_flow_sequence_errors_rejected(self):
        with self.assertRaises(pc.YamlError):
            self.parse("a: [1, [2]]\n")
        with self.assertRaises(pc.YamlError):
            self.parse("a: [, 1]\n")
        with self.assertRaises(pc.YamlError):
            self.parse("a: [1, 2\n")

    def test_flow_mapping_rejected(self):
        with self.assertRaises(pc.YamlError):
            self.parse("a: {b: 1}\n")

    def test_anchor_and_multiline_rejected(self):
        with self.assertRaises(pc.YamlError):
            self.parse("a: &anchor 1\n")
        with self.assertRaises(pc.YamlError):
            self.parse("a: |\n  text\n")

    def test_unterminated_quote_rejected(self):
        with self.assertRaises(pc.YamlError):
            self.parse('a: "unterminated\n')

    def test_bad_indentation_rejected(self):
        with self.assertRaises(pc.YamlError):
            self.parse("a: 1\n    b: 2\n")

    def test_line_without_key_rejected(self):
        with self.assertRaises(pc.YamlError):
            self.parse("a: 1\nnimporte quoi\n")

    def test_error_reports_line_number(self):
        with self.assertRaises(pc.YamlError) as ctx:
            self.parse("a: 1\nb: 2\nb: 3\n")
        self.assertIn("ligne 3", str(ctx.exception))


class PathValidationTest(unittest.TestCase):
    def test_resolve_path(self):
        data = {"urls": {"local": "http://x"}}
        self.assertEqual(pc.resolve_path(data, "urls.local"), (True, "http://x"))
        self.assertEqual(pc.resolve_path(data, "urls.prod"), (False, None))
        self.assertEqual(pc.resolve_path(data, "a.b.c"), (False, None))

    def test_resolve_path_list_index(self):
        data = {"people": [{"name": "A"}]}
        self.assertEqual(pc.resolve_path(data, "people.0.name"), (True, "A"))
        self.assertEqual(pc.resolve_path(data, "people.1.name"), (False, None))
        self.assertEqual(pc.resolve_path(data, "people.x"), (False, None))

    def test_presence_rules(self):
        self.assertFalse(pc.is_present(None))
        self.assertFalse(pc.is_present(""))
        self.assertFalse(pc.is_present("   "))
        self.assertFalse(pc.is_present([]))
        self.assertFalse(pc.is_present({}))
        self.assertTrue(pc.is_present("v"))
        self.assertTrue(pc.is_present(["x"]))
        self.assertTrue(pc.is_present({"a": 1}))


@unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema requis pour la validation")
class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.schema = self.write("schema.json", SCHEMA_JSON)

    def write(self, name, content):
        path = os.path.join(self.tmp.name, name)
        if content is None:
            if os.path.exists(path):
                os.remove(path)
            return path
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        return path

    def run_cli(self, context_name, content, extra=None):
        context = self.write(context_name, content)
        argv = ["--schema", self.schema, "--settings", context]
        if extra:
            argv.extend(extra)

        out = io.StringIO()
        with redirect_stdout(out):
            code = pc.main(argv)
        return code, out.getvalue()

    def test_complete_context(self):
        code, out = self.run_cli("context.yaml", COMPLETE_CONTEXT)
        self.assertEqual(code, pc.EXIT_COMPLETE)
        self.assertIn("Settings du projet complet.", out)
        self.assertNotIn("✗", out)
        self.assertNotIn("⚠", out)

    def test_incomplete_context_lists_missing_paths(self):
        code, out = self.run_cli(
            "context.yaml",
            "project:\n  name: X\nurls:\n  local: http://x\n",
        )
        self.assertEqual(code, pc.EXIT_INCOMPLETE)
        self.assertIn("✗ repository.gitlab.url", out)
        self.assertIn("⚠ project.description", out)
        self.assertIn("⚠ people", out)
        self.assertIn("Settings du projet incomplet.", out)

    def test_warnings_do_not_fail(self):
        context = COMPLETE_CONTEXT.replace(
            '  description: "Refonte du site Selectour"\n', ""
        )
        code, out = self.run_cli("context.yaml", context)
        self.assertEqual(code, pc.EXIT_COMPLETE)
        self.assertIn("⚠ project.description", out)
        self.assertIn("valide avec avertissements", out)

    def test_empty_required_value_counts_as_missing(self):
        # Une valeur vide est absente : incomplet, jamais une violation.
        code, out = self.run_cli(
            "context.yaml",
            'project:\n  name: ""\nurls:\n  local: http://x\n'
            'repository:\n  gitlab:\n    url: http://y\n',
        )
        self.assertEqual(code, pc.EXIT_INCOMPLETE)
        self.assertIn("✗ project.name", out)
        self.assertNotIn("format invalide", out)

    def test_empty_value_on_formatted_path_is_not_a_violation(self):
        # urls.local vide (squelette) : pas d'erreur de format uri,
        # seulement un chemin obligatoire manquant.
        code, out = self.run_cli(
            "context.yaml",
            'project:\n  name: X\nurls:\n  local: ""\n'
            'repository:\n  gitlab:\n    url: http://y\n',
        )
        self.assertEqual(code, pc.EXIT_INCOMPLETE)
        self.assertIn("✗ urls.local", out)
        self.assertNotIn("format invalide", out)

    def test_absent_context(self):
        code, out = self.run_cli("missing.yaml", None)
        self.assertEqual(code, pc.EXIT_ABSENT)
        self.assertIn("Settings du projet indisponible.", out)

    def test_invalid_yaml(self):
        code, out = self.run_cli("context.yaml", "a: 1\na: 2\n")
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("Settings du projet invalide.", out)

    def test_unknown_property_is_invalid(self):
        code, out = self.run_cli(
            "context.yaml",
            "project:\n  name: X\nurls:\n  local: http://x\nfoo: 1\n",
        )
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("Settings du projet invalide.", out)
        self.assertIn("propriété inconnue : foo", out)

    def test_type_violation_is_invalid(self):
        code, out = self.run_cli(
            "context.yaml",
            "project:\n  name:\n    - a\nurls:\n  local: http://x\n",
        )
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("Settings du projet invalide.", out)

    def test_format_violation_is_invalid(self):
        code, out = self.run_cli(
            "context.yaml",
            "project:\n  name: X\nurls:\n  local: pas d'url\n",
        )
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("format invalide (attendu : uri)", out)

    def test_nested_required_missing_is_invalid(self):
        code, out = self.run_cli(
            "context.yaml",
            "people:\n  - role: X\n",
        )
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("clé requise absente : name", out)

    def test_nested_format_violation_is_invalid(self):
        code, out = self.run_cli(
            "context.yaml",
            "people:\n  - name: A\n    email: pasunemail\n",
        )
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("people.0.email : format invalide (attendu : email)", out)

    def test_violations_dominate_incomplete(self):
        code, out = self.run_cli("context.yaml", "foo: 1\n")
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("Settings du projet invalide.", out)

    def test_summary_output(self):
        code, out = self.run_cli(
            "context.yaml",
            "project:\n  name: X\n",
            extra=["--summary"],
        )
        self.assertEqual(code, pc.EXIT_INCOMPLETE)
        self.assertIn("Settings du projet :", out)
        self.assertIn("⚠ incomplet", out)
        self.assertIn("  - urls.local", out)

    def test_summary_absent(self):
        code, out = self.run_cli("missing.yaml", None, extra=["--summary"])
        self.assertEqual(code, pc.EXIT_ABSENT)
        self.assertIn("✗ absent", out)

    def test_summary_invalid(self):
        code, out = self.run_cli(
            "context.yaml",
            "project:\n  name: X\nurls:\n  local: http://x\nfoo: 1\n",
            extra=["--summary"],
        )
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("✗ invalide", out)
        self.assertIn("propriété inconnue : foo", out)

    def test_status_file_written(self):
        status = os.path.join(self.tmp.name, "sub", "ctx.status")
        code, _ = self.run_cli(
            "context.yaml",
            "project:\n  name: Selectour\n",
            extra=["--status-file", status],
        )
        self.assertEqual(code, pc.EXIT_INCOMPLETE)

        with open(status, encoding="utf-8") as handle:
            content = handle.read()

        self.assertIn("state=incomplete\n", content)
        self.assertIn("project=Selectour\n", content)
        self.assertIn("missing_required=urls.local,repository.gitlab.url\n", content)
        self.assertIn("missing_recommended=project.description,people\n", content)
        self.assertIn("errors=\n", content)
        self.assertIn("generated_at=", content)

    def test_status_file_errors_line(self):
        status = os.path.join(self.tmp.name, "ctx.status")
        code, _ = self.run_cli(
            "context.yaml",
            "project:\n  name: X\nurls:\n  local: http://x\nfoo: 1\n",
            extra=["--status-file", status],
        )
        self.assertEqual(code, pc.EXIT_ERROR)

        with open(status, encoding="utf-8") as handle:
            content = handle.read()

        self.assertIn("state=invalid\n", content)
        self.assertIn("errors=(racine): propriété inconnue : foo", content)

    def test_status_file_for_absent_context(self):
        status = os.path.join(self.tmp.name, "ctx.status")
        code, _ = self.run_cli(
            "missing.yaml", None, extra=["--status-file", status]
        )
        self.assertEqual(code, pc.EXIT_ABSENT)

        with open(status, encoding="utf-8") as handle:
            self.assertIn("state=absent\n", handle.read())

    def test_missing_schema_is_an_error(self):
        context = self.write("context.yaml", COMPLETE_CONTEXT)
        out = io.StringIO()
        with redirect_stdout(out):
            code = pc.main([
                "--schema", os.path.join(self.tmp.name, "nope.json"),
                "--settings", context,
            ])
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("schéma illisible", out.getvalue())

    def test_broken_schema_json_is_an_error(self):
        schema = self.write("broken.json", "{pas du json")
        context = self.write("context.yaml", COMPLETE_CONTEXT)
        out = io.StringIO()
        with redirect_stdout(out):
            code = pc.main(["--schema", schema, "--settings", context])
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("schéma JSON invalide", out.getvalue())


@unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema requis pour la validation")
class RealSchemaTest(unittest.TestCase):
    """Cohérence entre le schéma de référence, l'exemple et un contexte réel."""

    def run_real(self, context_path):
        out = io.StringIO()
        with redirect_stdout(out):
            code = pc.main([
                "--schema", REAL_SCHEMA,
                "--settings", context_path,
            ])
        return code, out.getvalue()

    def real_settings_file(self, text):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as handle:
            handle.write(text)
            path = handle.name
        self.addCleanup(os.remove, path)
        return path

    def test_real_schema_loads(self):
        schema, required, recommended = pc.load_schema(REAL_SCHEMA)
        self.assertEqual(schema["$schema"],
                         "https://json-schema.org/draft/2020-12/schema")
        self.assertIn("project.name", required)
        self.assertIn("conventions.main_branches", recommended)

    def test_real_example_is_incomplete_but_valid(self):
        # Le squelette : valeurs vides = absentes, aucune violation.
        code, out = self.run_real(REAL_EXAMPLE)
        self.assertEqual(code, pc.EXIT_INCOMPLETE)
        self.assertIn("Settings du projet incomplet.", out)
        self.assertNotIn("Settings du projet invalide.", out)

    def test_real_context_is_complete(self):
        code, out = self.run_real(self.real_settings_file(REAL_CONTEXT))
        self.assertEqual(code, pc.EXIT_COMPLETE)
        self.assertIn("Settings du projet complet.", out)

    def test_real_schema_accepts_named_env_urls(self):
        # urls accepte les noms d'environnements libres (pre-production,
        # preprod, ...), comme la section environments.
        context = REAL_CONTEXT.replace(
            '  production: "https://www.example.com"\n',
            '  production: "https://www.example.com"\n'
            '  pre-production: "https://preprod.example.com"\n',
        )
        code, out = self.run_real(self.real_settings_file(context))
        self.assertEqual(code, pc.EXIT_COMPLETE)
        self.assertIn("Settings du projet complet.", out)

    def test_real_schema_rejects_bad_env_name(self):
        # Un nom d'environnement hors motif (tiret bas) reste refusé.
        context = REAL_CONTEXT.replace(
            '  production: "https://www.example.com"\n',
            '  production: "https://www.example.com"\n'
            '  pre_production: "https://preprod.example.com"\n',
        )
        code, out = self.run_real(self.real_settings_file(context))
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("propriété inconnue : pre_production", out)

    def test_real_schema_validates_named_env_url_format(self):
        # La valeur d'une URL d'environnement libre reste validée en uri.
        context = REAL_CONTEXT.replace(
            '  production: "https://www.example.com"\n',
            '  production: "https://www.example.com"\n'
            '  pre-production: "pas d\'url"\n',
        )
        code, out = self.run_real(self.real_settings_file(context))
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn(
            "urls.pre-production : format invalide (attendu : uri)", out
        )

    def test_real_schema_accepts_ticket_labels(self):
        # tickets.labels : tags du board GitLab, dans l'ordre d'avancement.
        context = REAL_CONTEXT.replace(
            "conventions:\n",
            "tickets:\n"
            "  labels:\n"
            '    - name: "À faire"\n'
            '      description: "Ticket à prendre en charge."\n'
            '    - name: "En cours"\n'
            '      description: "Pris en charge dans une session."\n'
            "\n"
            "conventions:\n",
        )
        code, out = self.run_real(self.real_settings_file(context))
        self.assertEqual(code, pc.EXIT_COMPLETE)
        self.assertIn("Settings du projet complet.", out)

    def test_ticket_labels_are_strictly_optional(self):
        # Contrainte non évidente : le suivi des tags du board est
        # strictement optionnel. Absent, il ne doit déclencher aucun
        # avertissement (ni x-required ni x-recommended) : la règle de
        # suivi des tags du board (module gitlab) est alors ignorée.
        schema, required, recommended = pc.load_schema(REAL_SCHEMA)
        self.assertIn("tickets", schema["properties"])
        self.assertNotIn("tickets", required)
        self.assertNotIn("tickets.labels", required)
        self.assertNotIn("tickets", recommended)
        self.assertNotIn("tickets.labels", recommended)

    def test_real_schema_rejects_label_without_name(self):
        # Un tag sans nom reste refusé : la structure du vocabulaire
        # est stricte (clé name requise).
        context = REAL_CONTEXT.replace(
            "conventions:\n",
            "tickets:\n"
            "  labels:\n"
            '    - description: "Sans nom."\n'
            "\n"
            "conventions:\n",
        )
        code, out = self.run_real(self.real_settings_file(context))
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("clé requise absente : name", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
