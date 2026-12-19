"""Sources de commandes hôtes : socle livré et commandes du projet.

Les commandes sont des données, faciles à ajouter ou à retirer. Trois
sources, fusionnées **à chaque appel** (relecture : ajout, retrait ou
redéfinition effectifs sans redémarrage) :

1. le socle **code** (builtin.py : la CLI `boilersuit` elle-même) ;
2. le socle **déclaratif** : `host-runner/commands/*.yaml` — un fichier
   par commande, modifiable par l'humain (c'est là que vivent les
   commandes relais livrées, ex. `git.push`, `web.open`) ;
3. le projet : `host-commands.yaml` puis `host-commands.d/*.yaml` — un
   fichier par commande pour ajouter ou retirer au cas par cas.

La dernière définition d'un nom l'emporte (projet après socle,
`host-commands.d/` après `host-commands.yaml`) ; une entrée
`disabled: true` retire la commande, y compris celle du socle.

Le préfixe `boilersuit.` reste réservé : un projet peut **redéfinir ou
retirer** une commande du socle, pas en créer une nouvelle — sinon le
catalogue projet pourrait faire passer une commande pour la famille de
confiance.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import builtin
import catalog
from catalog import Alias, CatalogError

REPO_ROOT = Path(__file__).resolve().parents[2]

# Commandes relais du socle livré, un fichier par commande.
SOCLE_COMMANDS_DIR = REPO_ROOT / "host-runner" / "commands"

SOCLE_PREFIX = "boilersuit."


@dataclass(frozen=True)
class Sources:
    """Commandes effectives, séparées par origine, retraits inclus."""

    socle: dict[str, Alias]
    project: dict[str, Alias]
    retired: frozenset[str]

    def aliases(self) -> dict[str, Alias]:
        """Carte d'exécution : le projet l'emporte sur le socle."""
        return {**self.socle, **self.project}


def load_socle() -> dict[str, Alias | None]:
    """Socle : builtin.py puis `host-runner/commands/*.yaml` (relecture)."""
    socle_raw: dict[str, Alias | None] = dict(builtin.BUILTIN)
    socle_raw.update(catalog.load_command_dir(SOCLE_COMMANDS_DIR))
    return socle_raw


def load_project(
    root: Path, socle: dict[str, Alias | None]
) -> dict[str, Alias | None]:
    """Commandes du projet, avec la règle du préfixe `boilersuit.`."""
    project_raw = catalog.load_project_commands(Path(root))

    for name, alias in project_raw.items():
        if alias is not None and name.startswith(SOCLE_PREFIX) and name not in socle:
            raise CatalogError(
                f"commande {name} : le préfixe {SOCLE_PREFIX} est réservé au socle — "
                "un projet peut redéfinir ou retirer une commande du socle, "
                "pas en créer une nouvelle"
            )

    return project_raw


def merge(
    socle_raw: dict[str, Alias | None], project_raw: dict[str, Alias | None]
) -> Sources:
    """Dernière définition d'un nom l'emporte ; `None` = retrait."""
    merged: dict[str, Alias | None] = {**socle_raw, **project_raw}
    retired = frozenset(name for name, alias in merged.items() if alias is None)
    effective = {name: alias for name, alias in merged.items() if alias is not None}

    socle = {
        name: alias
        for name, alias in effective.items()
        if name in socle_raw and name not in project_raw
    }
    project = {
        name: alias for name, alias in effective.items() if name in project_raw
    }

    return Sources(socle=socle, project=project, retired=retired)


def load(root: Path) -> Sources:
    """Fusionne socle et commandes du projet (relecture des fichiers)."""
    socle_raw = load_socle()
    return merge(socle_raw, load_project(root, socle_raw))
