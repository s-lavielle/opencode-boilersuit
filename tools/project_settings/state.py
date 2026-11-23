"""Manifeste et état des fragments de schéma (modèle dérivé).

L'état effectif d'un fragment de settings est :

    (socle ∪ fermeture(assets actifs) ∪ enabled) − disabled

- **socle** : fragments `default: true`, toujours actifs sauf retrait
  explicite ;
- **fermeture** : fragments tirés transitivement par les `depends.settings`
  des modules, skills et règles actifs (arêtes souples, voir
  `deps.graph.closure_settings`) ;
- **enabled / disabled** : le manifeste `settings.yaml`, qui ne porte que
  les **écarts** — ajouts explicites hors fermeture, retraits explicites
  dans la fermeture. Le socle y est listé pour lisibilité (spécification),
  même s'il est déjà couvert par la formule.

Sans manifeste, l'état est purement dérivé (socle ∪ fermeture) : c'est
le cas des instances antérieures au manifeste, qui ne réclament donc que
les données des outils réellement actifs. Le manifeste est ensuite généré
systématiquement à l'ajout du projet (socle seul), et les écritures ne
posent que les écarts courants — jamais la dérivation.

Pourquoi la dérivation : le schéma de validation ne doit exiger que les
données des outils réellement actifs. Sans elle, un projet sans module
GitHub se voyait réclamer `repository.github.url` dès lors qu'aucun
manifeste n'avait jamais été écrit — piège de migration constaté sur
refonte-stgs (2026-11-23). Voir aussi `tests/test_settings_state.py`
(tests de non-régression).
"""

from __future__ import annotations

from pathlib import Path

import assets.state as state

MANIFEST = "settings.yaml"

TITLE = "# Fragments de schéma actifs pour cette instance."
HINT = ("# Géré par `boilersuit asset enable|disable` "
        "— ne pas éditer à la main.")


# ------------------------------------------------------------ manifeste


def read_manifest(config_dir: Path | str | None) -> tuple[list[str], list[str]] | None:
    """(enabled, disabled), ou None si pas de manifeste."""
    if config_dir is None:
        return None
    return state.read_manifest(Path(config_dir), MANIFEST)


def has_manifest(config_dir: Path | str | None) -> bool:
    return read_manifest(config_dir) is not None


def write_manifest(config_dir: Path | str, enabled: list[str],
                   disabled: list[str]) -> None:
    state.write_manifest(Path(config_dir), MANIFEST, TITLE, HINT,
                         enabled, disabled)


def generate_manifest(config_dir: Path | str, fragments) -> bool:
    """Génère le manifeste initial (socle seul) s'il n'existe pas.

    Systématique à l'ajout d'un projet : l'état dérivé reste le vrai
    état, mais le manifeste matérialise sur disque le point de départ et
    accueille ensuite les seules dérogations. Idempotent.
    """
    if has_manifest(config_dir):
        return False
    write_manifest(config_dir, sorted(socle_names(fragments)), [])
    return True


def split_state(fragments, state_set: set[str],
                closure: set[str] | None = None) -> tuple[list[str], list[str]]:
    """Éclate un état voulu en écarts de manifeste (enabled, disabled).

    `enabled` : socle (listé pour lisibilité) + ajouts explicites hors de
    la base dérivée ; `disabled` : retraits explicites dans la base. Le
    reste est dérivé : jamais écrit.
    """
    socle = socle_names(fragments)
    base = socle | set(closure or ())
    wanted = set(state_set)
    return sorted(socle | (wanted - base)), sorted(base - wanted)


def closure_for(graph, asset_nodes, fragments,
                enabled, disabled) -> set[str]:
    """Fermeture des fragments depuis les actifs et les dérogations.

    `asset_nodes` : nœuds (kind, name) des modules, skills et règles
    actifs. Les fragments explicitement activés tirent eux aussi leurs
    dépendances (fragment -> fragment) : une dérogation isolée n'est
    jamais cassée par un prérequis inactif.
    """
    explicit = (set(enabled) - set(disabled)) & set(fragments)
    seeds = set(asset_nodes) | {("settings", name) for name in explicit}
    return graph.closure_settings(seeds)


# ---------------------------------------------------------------- état


def socle_names(fragments) -> set[str]:
    return state.socle_names(fragments)


def effective_state(config_dir: Path | str | None, fragments,
                    closure: set[str] | None = None) -> set[str]:
    """(socle ∪ fermeture ∪ enabled) − disabled ; dérivé sans manifeste.

    `closure` : fragments tirés par les assets actifs (deps.graph
    `closure_settings`) ; None = aucune dérivation (catalogue seul).
    """
    if not fragments:
        return set()
    base = socle_names(fragments) | set(closure or ())
    got = read_manifest(config_dir)
    if got is None:
        return base
    enabled, disabled = got
    return (base | set(enabled)) - set(disabled)


def evolve(config_dir: Path | str, fragments, graph, asset_nodes,
           adds: set[str] = frozenset(), drops: set[str] = frozenset()) -> set[str]:
    """Applique ajouts/retraits explicites, réécrit les écarts, rend l'état.

    `graph` / `asset_nodes` : graphe des dépendances et actifs des
    familles module/skill/rule (voir `closure_for`). Seuls les écarts sont
    écrits : les entrées redevenues dérivées (un ajout couvert par la
    fermeture, un retrait hors fermeture) sont retirées du manifeste — il
    reflète les choix de l'utilisateur, pas la dérivation, qui suit les
    actifs sans y être figée.
    """
    socle = socle_names(fragments)
    old = read_manifest(config_dir)
    enabled_old, disabled_old = old if old else (sorted(socle), [])
    enabled = (set(enabled_old) | set(adds)) - set(drops)
    disabled = (set(disabled_old) | set(drops)) - set(adds)
    base = socle | closure_for(graph, asset_nodes, fragments, enabled, disabled)
    enabled_m = sorted(socle | (enabled - base))
    disabled_m = sorted(disabled & base)
    write_manifest(config_dir, enabled_m, disabled_m)
    return (base | set(enabled_m)) - set(disabled_m)
