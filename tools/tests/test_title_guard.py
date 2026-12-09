"""Garde de non-régression du préfixe d'état du titre de session.

Ce que ça protège : l'écueil des lots IDEA-021 / IDEA-022 — la garde
anti-écrasement de `plugins/ticket-question` ré-imposait le titre souhaité
et **écrasait les marqueurs d'état** (« ✓ », « ? », « ▶ », compteur
« [n/m] ») dans les sessions à ticket. Elle n'échappe aux renommages
volontaires que si sa regex de reconnaissance les accepte ; si elle cesse
de les accepter, le marqueur saute silencieusement — aucune suite de tests
ne le montrait. Ce test rejoue la regex **lue dans la source du plugin**
(pas de copie) contre les titres préfixés attendus.

Les deux moteurs (JS du plugin, `re` de ce test) partagent la syntaxe de
cette regex : les classes `[✓?▶]`, `\d`, `\s` et les échappements `\/`
s'y lisent de la même façon.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins" / "ticket-question" / "index.js"


def status_mark():
    """Regex STATUS_MARK du plugin, extraite de sa source et compilée."""
    text = PLUGIN.read_text(encoding="utf8")
    m = re.search(r"const STATUS_MARK = /(.*)/", text)
    if not m:
        raise AssertionError(
            "const STATUS_MARK introuvable dans " + str(PLUGIN)
        )
    return re.compile(m.group(1))


class TestTitleStatusMark(unittest.TestCase):
    def test_prefixes_et_compteur_reconnus(self):
        """Les renommages volontaires (marqueur, compteur) sont adoptés."""
        mark = status_mark()
        for title in (
            "▶ [1/5] #12 — corriger le login",
            "▶ [2/6] #12 — corriger le login",
            "? [2/5] #12 — corriger le login",
            "✓ [5/5] #12 — corriger le login",
            "✓ [2/6] #12 — corriger le login",
            "▶ [1/1] renommer le module",
            "[2/5] #12 — corriger le login",
            "▶ #12 — corriger le login",
            "? #12 — corriger le login",
            "✓ #12 — corriger le login",
        ):
            with self.subTest(title=title):
                self.assertTrue(mark.search(title), title)

    def test_titres_ordinaires_non_reconnus(self):
        """Un auto-titre nu reste un auto-titre : la garde le ré-impose."""
        mark = status_mark()
        for title in (
            "#12 — corriger le login",
            "corriger le login",
            "2/5 corriger le login",
            "[abc] corriger le login",
        ):
            with self.subTest(title=title):
                self.assertFalse(mark.search(title), title)


if __name__ == "__main__":
    unittest.main()
