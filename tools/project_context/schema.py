"""Validation par chemins du contexte (code déplacé de tools/project_context.py)."""

# ============================================================
# Validation par chemins
# ============================================================

import os

from .yaml import YamlError, load_yaml_file


def resolve_path(data, path):
    """Retourne (trouve, valeur) pour un chemin du type `urls.production`."""
    current = data

    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return False, None
        current = current[part]

    return True, current


def is_present(value):
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return True


def load_schema(path):
    data = load_yaml_file(path)

    def paths_of(key):
        value = data.get(key)
        if value is None:
            return []
        if not isinstance(value, list):
            raise YamlError("la liste '%s' du schéma est invalide" % key)
        result = []
        for item in value:
            if not isinstance(item, str) or not item.strip():
                raise YamlError("chemin invalide dans '%s' : %r" % (key, item))
            result.append(item.strip())
        return result

    return paths_of("required"), paths_of("recommended")


def check_paths(paths, context):
    """Liste [(chemin, present)] dans l'ordre du schema."""
    results = []
    for path in paths:
        _, value = resolve_path(context, path)
        results.append((path, is_present(value)))
    return results


def project_label(context, context_path):
    if isinstance(context, dict):
        _, name = resolve_path(context, "project.name")
        if is_present(name):
            return str(name).strip()

    # Repli : nom de l'instance OpenCode (…/<instance>/.config/opencode/...).
    directory = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(context_path)
    )))
    return os.path.basename(directory)
