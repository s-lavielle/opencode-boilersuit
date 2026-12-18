#!/usr/bin/env python3
"""Cohérence des vrais catalogues du dépôt : toute dépendance nomme un asset.

Non-régression (refonte de la topologie modules/, 2026-12-18) : les
skill.yaml déclaraient `depends.modules` avec les anciens noms de modules
(`gitlab`, `project-runner`) ; après le renommage en auteur/bibliotheque,
ces skills sont restés « en attente » alors que leurs modules étaient
actifs — aucune erreur, seulement des skills morts, vus sur une instance
réelle (`asset list`). Le graphe tolère à l'exécution une dépendance
« inconnue » ; dans le catalogue, un nom qui ne résout pas est un
renommage raté ou un asset oublié : ce test le refuse.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.sources import family_sources  # noqa: E402
from module_config import load_modules  # noqa: E402
from profile_config.catalog import load_profiles  # noqa: E402
from project_settings.catalog import load_fragments  # noqa: E402
from rule_config.catalog import load_rules  # noqa: E402
from skill_config.catalog import load_skills  # noqa: E402


def _catalogues() -> dict[str, dict]:
    return {
        "modules": load_modules(family_sources("modules")),
        "skills": load_skills(family_sources("skills")),
        "rules": load_rules(family_sources("rules")),
        "settings": load_fragments(family_sources("settings")),
    }


class DependsConnusTest(unittest.TestCase):
    """Chaque `depends.*` des assets réels nomme un asset du catalogue."""

    def test_depends_nomment_des_assets_connus(self):
        catalogues = _catalogues()
        connus = {key: set(items) for key, items in catalogues.items()}
        suspects = []
        for famille, items in catalogues.items():
            for name, asset in items.items():
                for kind, names in asset.depends.items():
                    for dep in names:
                        if dep not in connus[kind]:
                            suspects.append(f"{famille} {name} → {kind} {dep}")
        self.assertEqual(
            suspects, [],
            "dépendances orphelines dans les catalogues (renommage raté "
            "ou asset oublié) :\n" + "\n".join(suspects))

    def test_profils_incluent_des_assets_connus(self):
        connus = {key: set(items) for key, items in _catalogues().items()}
        suspects = []
        for profile in load_profiles().values():
            for kind, names in profile.includes.items():
                for name in names:
                    if name not in connus[kind]:
                        suspects.append(f"profil {profile.name} → {kind} {name}")
        self.assertEqual(
            suspects, [],
            "inclusions orphelines dans profiles.yaml :\n" + "\n".join(suspects))


if __name__ == "__main__":
    unittest.main()
