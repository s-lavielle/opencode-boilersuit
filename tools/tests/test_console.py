"""Format console : étiquettes de statut et couleurs conditionnelles.

Verrouille l'harmonisation des sorties de diagnostic : une ligne de
statut nue (« OK module x ») sort au format console (« [OK] module x »),
à la couleur du statut — le même format que les lignes MCP. Origine :
demande du 2026-12-20, deux formats voisins dans une même sortie de
démarrage (« OK module x » nue, « [OK] MCP x connecté. »).
"""

import contextlib
import io
import os
import unittest
from unittest import mock

from common import console


class StatusLineTest(unittest.TestCase):
    """Le préfixe de statut nu devient son étiquette console."""

    def render(self, line: str) -> str:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            console.status_line(line)
        return out.getvalue().rstrip("\n")

    def test_ok_devient_etiquette(self):
        self.assertEqual(self.render("OK module t/alpha (node)"),
                         "[OK] module t/alpha (node)")

    def test_en_attente_devient_warn(self):
        self.assertEqual(
            self.render("EN ATTENTE module t/a : nécessite : module t/b"),
            "[WARN] module t/a : nécessite : module t/b")

    def test_avertissement_devient_warn(self):
        self.assertEqual(self.render("AVERTISSEMENT module t/a : détail"),
                         "[WARN] module t/a : détail")

    def test_probleme_devient_error(self):
        self.assertEqual(self.render("PROBLEME module t/a : détail"),
                         "[ERROR] module t/a : détail")

    def test_erreur_devient_error(self):
        self.assertEqual(self.render("ERREUR fragment : détail"),
                         "[ERROR] fragment : détail")

    def test_autre_ligne_inchangee(self):
        # Les lignes sans statut (rapports, notes) ne sont pas touchées.
        self.assertEqual(self.render("dépendances tirées : module t/b"),
                         "dépendances tirées : module t/b")
        self.assertEqual(self.render("NOTE module t/a : rebuild image"),
                         "NOTE module t/a : rebuild image")

    def test_probleme_reste_sur_stdout(self):
        # Le rapport ne se scinde pas : [ERROR] reste dans le flux du
        # rapport, comme les autres lignes de statut.
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            console.status_line("PROBLEME module t/a : détail")
        self.assertIn("[ERROR] module t/a : détail", out.getvalue())


class CouleurTest(unittest.TestCase):
    """La couleur suit le statut, uniquement quand le flux l'accepte."""

    def test_couleur_quand_tty(self):
        out = io.StringIO()
        with mock.patch.object(console, "use_color", return_value=True), \
                contextlib.redirect_stdout(out):
            console.status_line("OK module t/alpha")
        self.assertEqual(out.getvalue().rstrip("\n"),
                         f"{console.GREEN}[OK]{console.NC} module t/alpha")

    def test_sans_couleur_sans_tty(self):
        # Flux capturé (pas un TTY) : l'étiquette reste, sans codes ANSI —
        # rendu déterministe (cf. test_module_config, NO_COLOR).
        self.assertEqual(StatusLineTest().render("OK module t/alpha"),
                         "[OK] module t/alpha")

    def test_no_color_sur_tty(self):
        stream = mock.Mock()
        stream.isatty.return_value = True
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}):
            self.assertFalse(console.use_color(stream))
        self.assertTrue(console.use_color(stream))


if __name__ == "__main__":
    unittest.main()
