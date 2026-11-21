#!/usr/bin/env python3
"""Tests de l'édition ciblée de project-context.yaml (project_context/edit).

Pourquoi ces tests : le contexte projet est un document **rédigé** —
commentaires, exemples, valeurs déjà renseignées — que l'on complète
sans jamais le réécrire. Ils protègent la préservation du texte hors de
la valeur remplacée (le moindre re-dump casserait la doc inline du
squelette) et le refus d'écrire sur un chemin qui n'est pas une feuille
scalaire (liste, objet, clé absente) — écriture aveugle = corruption du
contexte.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_project_context_edit.py
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from project_context.edit import quote_scalar, scalar_line, set_scalar  # noqa: E402
from project_context.yaml import parse_yaml  # noqa: E402

BASE = """\
# En-tête commenté — ne doit jamais bouger.
project:
  name: ""  # nom du projet
  description: ""

urls:
  local: ""
  # commentaire isolé
  staging: ""

people:
  - name: "X"
    email: ""

conventions:
  exchange_dir: "tmp"

tickets:
"""


class SetScalarTest(unittest.TestCase):
    def test_remplace_la_valeur(self):
        text, ok = set_scalar(BASE, "urls.staging", "https://s.example.org")
        self.assertTrue(ok)
        self.assertEqual(parse_yaml(text)["urls"]["staging"],
                         "https://s.example.org")

    def test_preserve_commentaires_et_autres_lignes(self):
        text, ok = set_scalar(BASE, "urls.local", "http://localhost")
        self.assertTrue(ok)
        self.assertTrue(text.startswith("# En-tête commenté"))
        self.assertIn('  # commentaire isolé', text)
        self.assertIn('  name: ""  # nom du projet', text)  # intact
        self.assertIn('  description: ""', text)             # intact

    def test_preserve_le_commentaire_de_fin_de_ligne(self):
        text, _ = set_scalar(BASE, "project.name", "demo")
        self.assertIn('  name: "demo"  # nom du projet', text)

    def test_echappements_relisibles(self):
        value = 'un "texte" avec \\ et #'
        text, ok = set_scalar(BASE, "project.name", value)
        self.assertTrue(ok)
        self.assertEqual(parse_yaml(text)["project"]["name"], value)

    def test_cle_vide_sans_bloc_est_une_feuille(self):
        text, ok = set_scalar(BASE, "tickets", "aucun")
        self.assertTrue(ok)
        self.assertEqual(parse_yaml(text)["tickets"], "aucun")

    def test_quote_scalar(self):
        self.assertEqual(quote_scalar('a"b\\c'), '"a\\"b\\\\c"')


class RefusTest(unittest.TestCase):
    """Jamais d'écriture hors d'une feuille scalaire."""

    def test_chemin_absent(self):
        text, ok = set_scalar(BASE, "urls.production", "https://p")
        self.assertFalse(ok)
        self.assertEqual(text, BASE)

    def test_bloc_parent(self):
        for path in ("project", "urls", "conventions.exchange_dir.suite"):
            text, ok = set_scalar(BASE, path, "x")
            self.assertFalse(ok, path)
            self.assertEqual(text, BASE)

    def test_traversee_de_liste(self):
        text, ok = set_scalar(BASE, "people.email", "e@example.org")
        self.assertFalse(ok)
        self.assertEqual(text, BASE)

    def test_liste_non_feuille(self):
        # `people` est un bloc de séquence : pas une valeur scalaire.
        self.assertIsNone(scalar_line(BASE, "people"))

    def test_texte_indentation_deja_presente(self):
        text, ok = set_scalar(BASE, "project.description", "d")
        self.assertTrue(ok)
        self.assertIn('  description: "d"', text)


if __name__ == "__main__":
    unittest.main()
