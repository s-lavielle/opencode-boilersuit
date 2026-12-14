"""Garde de non-régression du préfixe d'état du titre de session.

Ce que ça protège : l'écueil des lots IDEA-021 / IDEA-022 — la garde
anti-écrasement de `plugins/session-status-to-title` ré-imposait le titre souhaité
et **écrasait les marqueurs d'état** (« ✓ », « ? », « ▶ ») dans les
sessions à ticket. Elle n'échappe aux renommages d'état que si sa regex
de reconnaissance les accepte ; si elle cesse de les accepter, le marqueur
saute silencieusement — aucune suite de tests ne le montrait. Ce test
rejoue la regex **lue dans la source du plugin** (pas de copie) contre les
titres préfixés attendus.

Depuis l'automatisation des marqueurs (2026-12-12), la même regex sert à
distinguer un renommage d'état d'un auto-titre nu : les formes compactes
(« ▶[1/5] … », « ✓terminé ») doivent être reconnues, sans quoi elles
seraient traitées en auto-titres et **normalisées à tort**. Le test couvre
aussi le dégagement du préfixe (intitulé seul), qui normalise les vieux
titres au compteur « [n/m] » — compteur retiré de la règle.

Les deux moteurs (JS du plugin, `re` de ce test) partagent la syntaxe de
cette regex : les classes `[✓?▶]`, `\\d`, `\\s` et les échappements `\\/`
s'y lisent de la même façon.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins" / "session-status-to-title" / "index.js"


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
    def test_prefixes_reconnus(self):
        """Les renommages d'état (marqueur, compteur hérité) sont adoptés."""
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
            "✕ #12 — corriger le login",
            "✓ #12 — corriger le login",
        ):
            with self.subTest(title=title):
                self.assertTrue(mark.search(title), title)

    def test_formes_compactes_reconnues(self):
        """Espace optionnel : « ▶[1/5] … » et « ✓terminé » sont des
        renommages d'état, pas des auto-titres à normaliser."""
        mark = status_mark()
        for title in (
            "▶[1/5] #12 — corriger le login",
            "▶corriger le login",
            "✓terminé",
            "✕interrompu",
            "?[2/5] #12 — corriger le login",
            "?que faire ?",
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

    def test_degageage_du_prefixe(self):
        """Retirer le préfixe donne l'intitulé seul — y compris pour les
        vieux titres au compteur « [n/m] », qui sont normalisés."""
        mark = status_mark()
        for title, base in (
            ("▶ [1/5] #12 — corriger le login", "#12 — corriger le login"),
            ("▶[1/5] #12 — corriger le login", "#12 — corriger le login"),
            ("? [2/5] #12 — corriger le login", "#12 — corriger le login"),
            ("✓ [5/5] #12 — corriger le login", "#12 — corriger le login"),
            ("✕ interrompu", "interrompu"),
            ("✕interrompu", "interrompu"),
            ("[2/5] #12 — corriger le login", "#12 — corriger le login"),
            ("✓terminé", "terminé"),
            ("#12 — corriger le login", "#12 — corriger le login"),
        ):
            with self.subTest(title=title):
                self.assertEqual(mark.sub("", title).strip(), base)


class TestMoteurBranché(unittest.TestCase):
    """Les déclencheurs du moteur de marqueurs restent branchés.

    Le moteur vit dans `plugins/session-status-to-title/index.js` : ces fils
    protègent les trois déclencheurs (outil `question`, skill
    `fin-session`, nouveau sujet) contre un effacement accidentel.
    """

    def test_declencheurs_presents(self):
        text = PLUGIN.read_text(encoding="utf8")
        for needle, why in (
            ('ctx.tool.hook("execute.before"', "pose « ? » / « ▶ » / « ✓ »"),
            ('ctx.tool.hook("execute.after"', "retrait « ? »"),
            ("fin-session", "pose « ✓ »"),
            ('MARKERS = { working: "▶", waiting: "?", interrupted: "✕", done: "✓" }',
             "table des marqueurs"),
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, text, why)


if __name__ == "__main__":
    unittest.main()
