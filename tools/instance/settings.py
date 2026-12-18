"""Settings du projet d'une instance (fichier `project-settings.yaml`).

Gestes, repris du bash :
- `init_project_settings` : migre les anciens noms, puis copie l'exemple
  si le settings est absent ;
- `sync_agent_settings` : duplique settings + état vers `<projet>/agent/settings/`
  (l'agent n'a pas accès au HOME d'instance) ;
- `show_settings_state` : affiche le résumé et régénère le fichier d'état ;
  jamais bloquant ;
- `validate_settings_report` : rapport détaillé, propage le code du
  validateur (0 complet, 1 incomplet, 2 absent, 3 erreur).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from common.console import info, warn
from common.errors import CommandError
from common.paths import CONFIG_TEMPLATE_DIR, SETTINGS_DIR
from instance.identity import Instance
from project_settings.cli import main as settings_main

SETTINGS_SCHEMA = CONFIG_TEMPLATE_DIR / "project-settings.schema.json"
SETTINGS_EXAMPLE = CONFIG_TEMPLATE_DIR / "project-settings.example.yaml"

# Anciens noms (vocabulaire « settings du projet », remplacé par « settings »
# le 2026-11-25) — migration au premier start/restart/sync, sans jamais
# toucher aux données. Non-régression : les instances déjà migrées par une
# ancienne génération d'outillage gardent les deux générations de fichiers
# côte à côte (état mixte, constaté sur Refonte STGS) — voir
# `migrate_instance_settings` et tests/test_settings_migration.py.
LEGACY_FILES = {
    "project-context.yaml": "project-settings.yaml",
    "project-context.status": "project-settings.status",
    "project-context.schema.json": "project-settings.schema.json",
    "project-context.example.yaml": "project-settings.example.yaml",
    "project-context.schema.yaml": "project-settings.schema.yaml",
}
LEGACY_MANIFEST = "contexts.yaml"

# Fichiers régénérés ou recopiés à chaque synchro : leur ancienne copie ne
# porte aucune donnée, un état mixte peut la retirer sans risque.
GENERATED = {"project-context.status", "project-context.schema.json",
             "project-context.example.yaml", "project-context.schema.yaml"}


def _is_skeleton(path: Path) -> bool:
    """Vrai si le YAML ne porte que des valeurs vides ou par défaut.

    Squelette recopié du gabarit : seules des valeurs vides ou identiques
    à celles du gabarit (`project-settings.example.yaml`, ex.
    `exchange_dir: "tmp"`) — jamais de données propres au projet.
    """
    try:
        from project_settings.yaml import load_yaml_file

        data = load_yaml_file(path) or {}
        template = (load_yaml_file(SETTINGS_EXAMPLE) or {}
                    if SETTINGS_EXAMPLE.is_file() else {})
    except Exception:  # noqa: BLE001 — illisible : on ne tranche pas
        return False

    def filled(node, ref) -> bool:
        if isinstance(node, dict):
            ref = ref if isinstance(ref, dict) else {}
            return any(filled(v, ref.get(k)) for k, v in node.items())
        if isinstance(node, list):
            return any(filled(v, None) for v in node)
        return node not in (None, "") and node != ref

    return not filled(data, template)


def _migrate_names(src_dir: Path, label: str, dst_dir: Path | None = None) -> None:
    """Renomme les anciens fichiers d'un répertoire — état mixte géré.

    `dst_dir` vaut `src_dir` sauf pour les miroirs, qui changent de
    répertoire (`agent/context/` → `agent/settings/`).

    - ancien seul : renommé vers le nouveau nom (aucune donnée perdue) ;
    - les deux : le fichier régénéré ou le squelette recopié est retiré
      (source de vérité : le nouveau nom) ; des données divergentes ne
      sont **jamais** supprimées, elles sont signalées pour comparaison
      humaine.
    """
    dst_dir = dst_dir or src_dir
    for old_name, new_name in LEGACY_FILES.items():
        old, new = src_dir / old_name, dst_dir / new_name
        if not old.is_file():
            continue
        if not new.is_file():
            dst_dir.mkdir(parents=True, exist_ok=True)
            old.rename(new)
            info(f"Settings : {label} migré ({old} → {new}).")
            continue
        if old_name in GENERATED:
            old.unlink()
            info(f"Settings : {label} legacy retiré ({old}, "
                 "copie régénérée à chaque synchro).")
        elif _is_skeleton(old):
            old.unlink()
            info(f"Settings : squelette legacy retiré ({old}) — "
                 f"les données vivent dans {new}.")
        else:
            warn(f"Settings : état mixte — {old} et {new} portent tous deux "
                 "des données : tous les deux conservés, comparaison humaine "
                 f"requise (source de vérité : {new}).")


def migrate_instance_settings(instance: Instance) -> None:
    """Migration des anciens noms vers « settings » — idempotent.

    Fait suite au renommage de vocabulaire (2026-11-25) : chaque instance
    portant les anciens noms est migrée au premier start/restart/sync, sans
    jamais toucher aux données. Les miroirs `agent/context/project-*` du
    projet suivent ; `agent/context/` reste dédié aux contextes de session
    (skill sauve-context).
    """
    if instance.config_dir.is_dir():
        _migrate_names(instance.config_dir, "fichier de config")
        manifest = instance.config_dir / LEGACY_MANIFEST
        target = instance.config_dir / "settings.yaml"
        if manifest.is_file():
            if not target.is_file():
                _reset_legacy_manifest(instance.config_dir, manifest)
            else:
                warn(f"Settings : état mixte — {manifest} et {target} "
                     "coexistent : tous les deux conservés, comparaison "
                     "humaine requise.")

    # Miroirs du côté projet (agent/) : les contextes de session
    # (agent/context/*.md) sont intacts, seuls les settings bougent.
    agent_dir = instance.project_dir / "agent"
    old_agent = agent_dir / "context"
    new_agent = agent_dir / "settings"
    if old_agent.is_dir() and any(
            (old_agent / name).is_file() for name in LEGACY_FILES):
        _migrate_names(old_agent, "miroir agent/", new_agent)

    # Copie de règle périmée : `rules/contexte-projet.md` est la copie
    # installée de l'ancienne règle renommée `settings-projet` — la
    # génération installe les actives mais ne purge pas les copies
    # (traitées comme potentiellement personnelles).
    rules_dir = instance.config_dir / "rules"
    legacy_rule = rules_dir / "contexte-projet.md"
    if legacy_rule.is_file() and (rules_dir / "settings-projet.md").is_file():
        legacy_rule.unlink()
        info("Settings : copie de règle legacy retirée "
             "(rules/contexte-projet.md → rules/settings-projet.md).")


def _reset_legacy_manifest(config_dir: Path, legacy: Path) -> None:
    """Reset un ancien manifeste au socle — ses listes n'étaient pas des choix.

    L'ancien défaut « sans manifeste : tous actifs » faisait écrire à
    `asset enable|disable` la liste complète des actifs : ces entrées
    reflétaient la mécanique, pas des choix délibérés — figer le contenu
    reproduirait l'exigence de données hors cible (repository.github.url
    sans module github/github-mcp-server). Seuls les retraits explicites (`disabled`) sont
    conservés ; les entrées retirées sont listées dans le rapport, à
    re-expliciter via `boilersuit asset enable <projet> <fragment>
    --type settings`.
    """
    from assets.state import read_manifest as read_split
    from project_settings.catalog import load_fragments
    from project_settings.state import socle_names, write_manifest

    enabled, disabled = read_split(config_dir, legacy.name) or ([], [])
    socle = socle_names(load_fragments())
    write_manifest(config_dir, sorted(socle), list(disabled))
    legacy.unlink()
    info(f"Settings : manifeste legacy reseté au socle "
         f"({legacy.name} → settings.yaml).")
    retraites = sorted(set(enabled) - socle)
    if retraites:
        info("  Entrées retirées du manifeste (à re-expliciter via "
             "`asset enable --type settings` si besoin) : "
             + ", ".join(retraites))


def _settings_file(instance: Instance):
    """Fichier settings de l'instance, avec repli sur l'ancien nom.

    `validate-settings` (ou un démarrage antérieur à la migration) ne doit
    pas dire « absent » alors que l'instance porte encore l'ancien nom.
    """
    if instance.settings_file.is_file():
        return instance.settings_file
    legacy = instance.config_dir / "project-context.yaml"
    return legacy if legacy.is_file() else instance.settings_file


def init_project_settings(instance: Instance) -> bool:
    """Migre les anciens noms, puis crée squelette et manifeste si absents.

    Le manifeste `settings.yaml` est généré systématiquement à l'ajout du
    projet (socle seul) : l'état reste dérivé des assets actifs, mais les
    dérogations ont un fichier pour s'inscrire. Idempotent.
    """
    migrate_instance_settings(instance)
    created = False
    if not instance.settings_file.is_file() and SETTINGS_EXAMPLE.is_file():
        instance.settings_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SETTINGS_EXAMPLE, instance.settings_file)
        info(f"Settings du projet initialisé : {instance.settings_file}")
        created = True
    try:
        from project_settings.catalog import load_fragments
        from project_settings.state import generate_manifest

        if generate_manifest(instance.config_dir, load_fragments()):
            info(f"Manifeste settings généré : "
                 f"{instance.config_dir / 'settings.yaml'}")
            created = True
    except Exception as exc:  # noqa: BLE001 — jamais bloquant
        warn(f"Manifeste settings non généré ({exc}).")
    return created


def sync_agent_settings(instance: Instance) -> None:
    """Copie settings + état vers `<projet>/agent/settings/` (duplication assumée)."""
    agent_dir = instance.project_dir / "agent" / "settings"
    agent_dir.mkdir(parents=True, exist_ok=True)
    if instance.settings_status_file.is_file():
        shutil.copyfile(instance.settings_status_file, agent_dir / "project-settings.status")
    if instance.settings_file.is_file():
        shutil.copyfile(instance.settings_file, agent_dir / "project-settings.yaml")


def show_settings_state(instance: Instance) -> None:
    """Résumé + fichier d'état. Jamais bloquant : un settings absent n'arrête rien."""
    try:
        settings_main([
            "--settings", str(_settings_file(instance)),
            "--config-dir", str(instance.config_dir),
            "--status-file", str(instance.settings_status_file),
            "--summary",
        ])
    except SystemExit:  # argparse du validateur
        pass
    except Exception as exc:  # noqa: BLE001 — informatif uniquement
        warn(f"Settings du projet : validation ignorée ({exc}).")


def validate_settings_report(instance: Instance) -> int:
    """Rapport détaillé. Retourne 0 complet, 1 incomplet, 2 absent, 3 erreur.

    Le schéma est assemblé depuis les fragments du catalogue (`settings/`),
    selon l'état de l'instance (manifeste `settings.yaml`) — voir
    project_settings/assembly.py.
    """
    if not SETTINGS_DIR.is_dir():
        raise CommandError(
            f"Catalogue de fragments introuvable : {SETTINGS_DIR}", exit_code=3)
    try:
        return settings_main([
            "--settings", str(_settings_file(instance)),
            "--config-dir", str(instance.config_dir),
            "--status-file", str(instance.settings_status_file),
        ])
    except SystemExit as exc:  # argparse du validateur
        code = exc.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        return 3  # SystemExit(message) : erreur, jamais un crash
    except Exception as exc:  # noqa: BLE001
        raise CommandError(str(exc), exit_code=3) from exc
