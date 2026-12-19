"""Garde de non-régression de renommage de vocabulaire.

Check **ratifié le 2026-11-25** (errata « Renommage en masse : les
casses silencieuses ») : un renommage de vocabulaire laisse des casses
que la suite de tests ne montre pas — catalogues qui se chargent vides,
miroirs lus à l'ancien chemin, chemins hybrides. Cette suite protège
les renommages passés et à venir.

Deux contrôles :

- `test_aucun_ancien_nom_actif` — balaye code, catalogues, gabarits et
  docs à la recherche des jetons périmés (tableau LEGACY_TOKENS à
  enrichir à chaque renommage), hors exclusions déclarées : fichiers
  qui manipulent légitimement les anciens noms (migration, repli de
  lecture), et lignes qui parlent *de* l'ancien nom (historique,
  migration, alias déprécié) ;
- `test_jsonschema_present_en_mode_strict` — les tests de validation
  des settings sont **sautés** sans `jsonschema` (hors image
  d'outillage) : un renommage ne se valide qu'avec la suite complète,
  `STRICT_TESTS=1 python3 -m unittest discover` refuse les sauts.

Troisième contrôle, procédural (pas automatisable) : rejouer un
`sync` sur une instance réelle et lire les messages de migration —
c'est lui qui a vu le cas sémantique (squelette et valeurs par défaut
du gabarit) que le balayage ne peut pas voir.
"""

import os
import re
import sys
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS_DIR))

# Racines balayées : code, gabarits, docs.
SCAN_ROOTS = ("tools", "host-runner", "config", "docs",
              "README.md", "INSTALL.md", "INSTALL-dev.md", ".gitignore")
SKIP_DIRS = ("__pycache__", ".venv", "node_modules", ".git")

# Jetons de l'ancien vocabulaire (« contexte projet », remplacé par
# « settings » le 2026-11-25). À enrichir : tout renommage ajoute ici
# les noms qu'il abandonne.
LEGACY_TOKENS = (
    "project_context",
    "context_config",
    "project-context",
    "contexts.yaml",
    "depends.contexts",
    "includes.contexts",
    "--type context",
    "agent/context/project-",
    "contexts/",
    '("context",',
    '"context",',
    # Renommage 2026-12-12 : le plugin `ticket-question` (question
    # d'ouverture + titre) est devenu `session-status-to-title` (titre,
    # marqueurs d'état, ouverture) — son périmètre avait débordé du nom.
    "ticket-question",
    # Renommage 2026-12-18 : la commande `asset` devient `module` — le
    # socle ne porte qu'une famille d'assets (les modules) : la
    # généricité « asset » de la commande n'a plus lieu d'être. Le
    # vocabulaire interne du moteur (`tools/assets`, « famille
    # d'assets », `Asset`) reste légitime : seuls les noms de commande
    # et son option de surface `--type` sont périmés.
    "boilersuit asset",
    "{PROG} asset",
    "cmd_asset",
    "commands/assets",
    "commands.assets",
    "boilersuit.asset.",
    "asset enable",
    "asset disable",
    "asset generate",
    "asset check",
    "asset list",
    "asset info",
    "asset active",
    "asset servers",
    "asset refresh-rules",
    "asset inconnu",
    "aucun asset",
    "nom d'asset",
    "--type T",
)

# Fichiers qui manipulent légitimement les anciens noms : ce test lui-même
# (il porte les jetons qu'il cherche), et les régions générées (repli de
# lecture : les marqueurs des générations précédentes sont reconnus pour
# mettre les instances existantes à jour).
LEGACY_OK_FILES = (
    "tools/tests/test_rename_guard.py",
    "tools/module_config/regions.py",
    "tools/module_config/agents_md.py",
)

# Lignes qui parlent *de* l'ancien nom : historique, migration, alias
# déprécié, mentions datées des fiches de knowledge.
LEGACY_OK_LINE = re.compile(
    r"devient|devenu|→|ancien|anciens|ancienne|legacy|historique|déprécié|alias"
    r"|avant migration|renomm|migré|migrée|migration|Mise à jour"
    r"|\.hook\(",  # hooks de session OpenCode (`hook("context")` = session)
    re.IGNORECASE,
)


def _scan_files():
    for root in SCAN_ROOTS:
        path = TOOLS_DIR.parent / root
        if path.is_file():
            yield path
        elif path.is_dir():
            for file in sorted(path.rglob("*")):
                if file.is_file() and not any(s in file.parts for s in SKIP_DIRS):
                    yield file


class VocabulaireLegacyTest(unittest.TestCase):
    """Aucun ancien nom de vocabulaire dans le contenu actif."""

    def test_aucun_ancien_nom_actif(self):
        suspects = []
        for file in _scan_files():
            rel = str(file.relative_to(TOOLS_DIR.parent))
            if rel in LEGACY_OK_FILES:
                continue
            try:
                lines = file.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            for lineno, line in enumerate(lines, 1):
                if LEGACY_OK_LINE.search(line):
                    continue
                for token in LEGACY_TOKENS:
                    if token in line:
                        suspects.append(f"{rel}:{lineno} — {token}")
        self.assertEqual(
            suspects, [],
            "anciens noms de vocabulaire encore actifs (les retirer, ou "
            "déclarer l'exclusion dans test_rename_guard.py si la mention "
            "est légitime) :\n" + "\n".join(suspects))


class JsonschemaStrictTest(unittest.TestCase):
    """Rejeu complet de la suite : STRICT_TESTS=1 (image d'outillage)."""

    def test_jsonschema_present_en_mode_strict(self):
        if os.environ.get("STRICT_TESTS") != "1":
            self.skipTest("rejeu complet : STRICT_TESTS=1 avec jsonschema installé")
        try:
            import jsonschema  # noqa: F401
        except ImportError as exc:  # pragma: no cover — dépend de l'env
            self.fail(f"STRICT_TESTS=1 mais jsonschema absent : {exc}")


if __name__ == "__main__":
    unittest.main()
