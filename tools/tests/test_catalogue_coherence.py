#!/usr/bin/env python3
"""Cohérence du vrai catalogue de modules : toute dépendance nomme un module.

Non-régression (refonte de la topologie modules/, 2026-12-18) : les
catalogues déclaraient `depends.modules` avec les anciens noms de
modules (`gitlab`, `project-runner`) ; après le renommage en
auteur/bibliotheque, les consommateurs sont restés « en attente » alors
que leurs modules étaient actifs — aucune erreur, seulement des éléments
morts, vus sur une instance réelle (`module list`). Le graphe tolère à
l'exécution une dépendance « inconnue » ; dans le catalogue, un nom qui
ne résout pas est un renommage raté ou un module oublié : ce test le
refuse.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.sources import family_sources  # noqa: E402
from module_config import load_modules  # noqa: E402


class DependsConnusTest(unittest.TestCase):
    """Chaque `depends.modules` des modules réels nomme un module du catalogue."""

    def test_depends_nomment_des_modules_connus(self):
        modules = load_modules(family_sources("modules"))
        connus = set(modules)
        suspects = []
        for name, mod in modules.items():
            for dep in mod.depends.get("modules", []):
                if dep not in connus:
                    suspects.append(f"module {name} → module {dep}")
        self.assertEqual(
            suspects, [],
            "dépendances orphelines dans le catalogue (renommage raté "
            "ou module oublié) :\n" + "\n".join(suspects))


class ServeursMcpTest(unittest.TestCase):
    """Homogénéité : chaque serveur MCP porte le nom de son module.

    Non-régression (alignement des serveurs, 2026-12-18) : les serveurs
    MCP utilisaient des noms historiques (`gitlab`, `mail-imap`, `mailmini`)
    sans lien avec l'identité des modules — trois identités par module. Le
    nom du serveur est le préfixe des outils en session : il suit
    l'identité `auteur/bibliotheque`.
    """

    def test_cle_serveur_egale_nom_du_module(self):
        suspects = []
        for name, mod in load_modules(family_sources("modules")).items():
            for server in mod.servers:
                if server != name:
                    suspects.append(f"module {name} → serveur {server}")
        self.assertEqual(
            suspects, [],
            "serveurs MCP sans l'identité du module (auteur/bibliotheque) :\n"
            + "\n".join(suspects))


if __name__ == "__main__":
    unittest.main()
