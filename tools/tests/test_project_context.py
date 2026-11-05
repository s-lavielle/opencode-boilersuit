#!/usr/bin/env python3
"""Tests unaires de tools/project_context.py.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/test_project_context.py
"""

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import project_context as pc  # noqa: E402

SCHEMA = """
version: 1

required:
  - project.name
  - urls.local
  - repository.gitlab.url

recommended:
  - project.description
  - people
"""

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

    def test_flow_collection_rejected(self):
        with self.assertRaises(pc.YamlError):
            self.parse("a: [1, 2]\n")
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

    def test_presence_rules(self):
        self.assertFalse(pc.is_present(None))
        self.assertFalse(pc.is_present(""))
        self.assertFalse(pc.is_present("   "))
        self.assertFalse(pc.is_present([]))
        self.assertFalse(pc.is_present({}))
        self.assertTrue(pc.is_present("v"))
        self.assertTrue(pc.is_present(["x"]))
        self.assertTrue(pc.is_present({"a": 1}))


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.schema = self.write("schema.yaml", SCHEMA)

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
        argv = ["--schema", self.schema, "--context", context]
        if extra:
            argv.extend(extra)

        out = io.StringIO()
        with redirect_stdout(out):
            code = pc.main(argv)
        return code, out.getvalue()

    def test_complete_context(self):
        code, out = self.run_cli("context.yaml", COMPLETE_CONTEXT)
        self.assertEqual(code, pc.EXIT_COMPLETE)
        self.assertIn("Contexte projet complet.", out)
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
        self.assertIn("Contexte projet incomplet.", out)

    def test_warnings_do_not_fail(self):
        context = COMPLETE_CONTEXT.replace(
            '  description: "Refonte du site Selectour"\n', ""
        )
        code, out = self.run_cli("context.yaml", context)
        self.assertEqual(code, pc.EXIT_COMPLETE)
        self.assertIn("⚠ project.description", out)
        self.assertIn("valide avec avertissements", out)

    def test_empty_required_value_counts_as_missing(self):
        code, out = self.run_cli(
            "context.yaml",
            'project:\n  name: ""\nurls:\n  local: x\n'
            'repository:\n  gitlab:\n    url: y\n',
        )
        self.assertEqual(code, pc.EXIT_INCOMPLETE)
        self.assertIn("✗ project.name", out)

    def test_absent_context(self):
        code, out = self.run_cli("missing.yaml", None)
        self.assertEqual(code, pc.EXIT_ABSENT)
        self.assertIn("Contexte projet indisponible.", out)

    def test_invalid_yaml(self):
        code, out = self.run_cli("context.yaml", "a: 1\na: 2\n")
        self.assertEqual(code, pc.EXIT_ERROR)
        self.assertIn("Contexte projet illisible.", out)

    def test_summary_output(self):
        code, out = self.run_cli(
            "context.yaml",
            "project:\n  name: X\n",
            extra=["--summary"],
        )
        self.assertEqual(code, pc.EXIT_INCOMPLETE)
        self.assertIn("Contexte projet :", out)
        self.assertIn("⚠ incomplet", out)
        self.assertIn("  - urls.local", out)

    def test_summary_absent(self):
        code, out = self.run_cli("missing.yaml", None, extra=["--summary"])
        self.assertEqual(code, pc.EXIT_ABSENT)
        self.assertIn("✗ absent", out)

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
        self.assertIn("generated_at=", content)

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
                "--schema", os.path.join(self.tmp.name, "nope.yaml"),
                "--context", context,
            ])
        self.assertEqual(code, pc.EXIT_ERROR)


if __name__ == "__main__":
    unittest.main(verbosity=2)
