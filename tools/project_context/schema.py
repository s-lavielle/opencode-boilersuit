"""Validation du contexte projet (code déplacé de tools/project_context.py).

Deux contrôles complémentaires :
- la présence : chemins des extensions `x-required` / `x-recommended` du
  schéma, sémantique historique obligatoire / recommandée ;
- la conformité : validation JSON Schema (types, formats, structure) par
  la bibliothèque `jsonschema`.
"""

# ============================================================
# Validation
# ============================================================

import json
import os
import re

from .yaml import YamlError


def resolve_path(data, path):
    """Retourne (trouve, valeur) pour un chemin du type `urls.production`
    ou `people.0.email` (index numérique dans une liste)."""
    current = data

    for part in path.split("."):
        if isinstance(current, list):
            if not part.isdigit() or int(part) >= len(current):
                return False, None
            current = current[int(part)]
            continue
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
    """Charge le schéma JSON Schema.

    Retourne (schema, required, recommended) : le schéma et les listes de
    chemins des extensions `x-required` / `x-recommended` (présence
    obligatoire ou recommandée).
    """
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise YamlError("schéma illisible : %s" % exc)
    except ValueError as exc:
        raise YamlError("schéma JSON invalide : %s" % exc)

    if not isinstance(data, dict):
        raise YamlError("schéma JSON invalide : objet attendu")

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

    return data, paths_of("x-required"), paths_of("x-recommended")


def check_paths(paths, context):
    """Liste [(chemin, present)] dans l'ordre du schema."""
    results = []
    for path in paths:
        _, value = resolve_path(context, path)
        results.append((path, is_present(value)))
    return results


def check_schema(context, schema):
    """Conformité au schéma JSON Schema : liste [(chemin, message)].

    Seules les violations portant sur une valeur présente sont retournées :
    une valeur vide (null, chaîne vide, collection vide) est considérée
    comme absente et relève de la présence (x-required / x-recommended),
    jamais de la typisation.
    """
    try:
        import jsonschema
    except ImportError as exc:
        raise YamlError(
            "bibliothèque 'jsonschema' absente : "
            "pip install 'jsonschema[format]' (voir INSTALL.md)"
        ) from exc

    validator = jsonschema.Draft202012Validator(
        schema, format_checker=jsonschema.FormatChecker()
    )
    violations = []
    for error in validator.iter_errors(context):
        path = ".".join(str(part) for part in error.absolute_path)
        if path:
            _, value = resolve_path(context, path)
            if not is_present(value):
                continue
        elif not is_present(context):
            continue
        violations.append((path or "(racine)", _message_court(error)))
    return violations


def _message_court(error):
    """Message concis en français ; repli sur le message jsonschema."""
    if error.validator == "format":
        return "format invalide (attendu : %s)" % error.validator_value
    match = re.search(r"'([^']+)'", error.message)
    key = match.group(1) if match else ""
    if error.validator == "required":
        return "clé requise absente : %s" % (key or error.message)
    if error.validator == "additionalProperties":
        return "propriété inconnue : %s" % (key or error.message)
    return error.message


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
