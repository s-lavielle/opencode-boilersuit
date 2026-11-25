#!/usr/bin/env python3
"""Tests de l'édition ciblée de project-settings.yaml (project_settings/edit).

Pourquoi ces tests : les settings du projet est un document **rédigé** —
commentaires, exemples, valeurs déjà renseignées — que l'on complète
sans jamais le réécrire. Ils protègent la préservation du texte hors de
la valeur remplacée (le moindre re-dump casserait la doc inline du
squelette) et le refus d'écrire sur un chemin qui n'est pas une feuille
scalaire (liste, objet, clé absente) — écriture aveugle = corruption du
contexte.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_project_settings_edit.py
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from project_settings.edit import (  # noqa: E402
    find_nodes,
    quote_scalar,
    retire,
    restore,
    scalar_line,
    set_scalar,
)
from project_settings.yaml import parse_yaml  # noqa: E402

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

    def test_traversee_de_liste_occurrence_unique(self):
        # Une seule occurrence : la valeur appartient à l'item, elle
        # s'écrit (décision 2026-11-22, nécessaire au réveil ciblé).
        text, ok = set_scalar(BASE, "people.email", "e@example.org")
        self.assertTrue(ok)
        self.assertIn('email: "e@example.org"', text)

    def test_traversee_de_liste_ambigue(self):
        base = ('people:\n  - name: "X"\n    email: ""\n'
                '  - name: "Y"\n    email: ""\n')
        text, ok = set_scalar(base, "people.email", "e@example.org")
        self.assertFalse(ok)  # deux intervenants : jamais d'écriture à l'aveugle
        self.assertEqual(text, base)

    def test_liste_non_feuille(self):
        # `people` est un bloc de séquence : pas une valeur scalaire.
        self.assertIsNone(scalar_line(BASE, "people"))

    def test_texte_indentation_deja_presente(self):
        text, ok = set_scalar(BASE, "project.description", "d")
        self.assertTrue(ok)
        self.assertIn('  description: "d"', text)


class SommeilTest(unittest.TestCase):
    """Mise en sommeil / réveil des valeurs (fragments désactivés).

    La valeur commentée reste à sa place structurelle et redevient
    exactement l'originale au réveil : la réversibilité est le contrat.
    """

    def test_retire_reveille_scalaire(self):
        text, count = retire(BASE, "urls.staging", "2026-11-22")
        self.assertEqual(count, 1)
        self.assertIn('# [désactivée 2026-11-22 urls.staging]   staging: ""', text)
        # Invisible pour le parseur : valeur absente, schéma intact.
        self.assertIsNone(parse_yaml(text)["urls"].get("staging"))
        text2, count2 = restore(text, "urls.staging")
        self.assertEqual(count2, 1)
        self.assertEqual(text2, BASE)  # réversible au caractère près

    def test_retire_reveille_bloc(self):
        base = "repository:\n  gitlab:\n    url: \"x\"  # note\n    project_id: \"1\"\n"
        text, count = retire(base, "repository.gitlab", "2026-11-22")
        self.assertEqual(count, 3)
        self.assertIn("# [désactivée 2026-11-22 repository.gitlab]   gitlab:", text)
        self.assertIn("# [désactivée 2026-11-22]     url: \"x\"  # note", text)
        self.assertNotIn("gitlab:", parse_yaml(text).get("repository") or {})
        text2, count2 = restore(text, "repository.gitlab")
        self.assertEqual((text2, count2), (base, 3))

    def test_retire_champ_de_liste(self):
        base = ('people:\n  - name: "X"\n    email: ""\n'
                '  - name: "Y"\n    email: ""\n')
        text, count = retire(base, "people.email", "2026-11-22")
        self.assertEqual(count, 2)  # un item = une unité
        self.assertIn('# [désactivée 2026-11-22 people.email]     email: ""', text)
        self.assertEqual(restore(text, "people.email"), (base, 2))

    def test_ne_commente_jamais_une_ligne_d_item(self):
        # `- name: "X"` EST l'item : le commenter ferait disparaître
        # l'item et casserait la liste. Le bloc parent couvre ce cas.
        base = ('people:\n  - name: "X"\n    email: ""\n'
                '  - name: "Y"\n    email: ""\n')
        text, count = retire(base, "people.name", "2026-11-22")
        self.assertEqual(count, 0)
        self.assertEqual(text, base)

    def test_reveil_unitaire(self):
        base = ('people:\n  - name: "X"\n    email: ""\n'
                '  - name: "Y"\n    email: ""\n')
        text, _ = retire(base, "people.email", "2026-11-22")
        # Une seule unité : celle de la ligne d'entête indiquée.
        first = [n for n in find_nodes(text, "people.email")][0]
        text2, count = restore(text, "people.email", first.num)
        self.assertEqual(count, 1)
        self.assertIn('    email: ""', text2)
        self.assertIn('# [désactivée', text2)  # l'autre item reste en sommeil

    def test_marqueur_historique_lisible(self):
        # « retiré » est la forme du 2026-11-22 : toujours lue.
        base = 'urls:\n  local: ""\n'
        text, _ = retire(base, "urls.local", "2026-11-22")
        legacy = text.replace("[désactivée ", "[retiré ")
        text2, count = restore(legacy, "urls.local")
        self.assertEqual((text2, count), (base, 1))

    def test_marqueur_avec_commentaire_en_ligne(self):
        text, _ = retire(BASE, "project.name", "2026-11-22")
        self.assertIn('# [désactivée 2026-11-22 project.name]   name: ""  '
                      '# nom du projet', text)
        text2, _ = restore(text, "project.name")
        self.assertEqual(text2, BASE)


if __name__ == "__main__":
    unittest.main()
