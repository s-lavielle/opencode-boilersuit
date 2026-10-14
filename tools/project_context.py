#!/usr/bin/env python3
"""Validation deterministe du contexte projet OpenCode.

Lit un schema YAML (`required` / `recommended`, listes de chemins) et un
contexte projet YAML, puis determine si le contexte est complet, incomplet,
absent ou illisible.

Cette validation est volontairement deterministe : elle n'utilise aucun modele
statistique. L'agent OpenCode se contente ensuite de l'etat produit ici.

Sous-ensemble YAML pris en charge (volontairement restreint) :
  - mappings imbriques par indentation ;
  - sequences block (`- valeur`, `- cle: valeur`) ;
  - scalaires simples et quotes (simple/double guillemets) ;
  - commentaires `#` en fin de ligne ou sur une ligne dediee ;
  - `null`, `~` ou valeur vide -> donnee absente.

Constructs rejetes explicitement (aucun parsing silencieux approximatif) :
  ancres et alias (`&`, `*`), tags (`!!`), scalaires multi-lignes (`|`, `>`),
  collections flow (`{}`, `[]`), tabulations d'indentation, cles dupliquees.

Codes de sortie :
  0   contexte complet (avertissements eventuels)
  1   contexte incomplet (information obligatoire manquante)
  2   contexte absent (project-context.yaml inexistant)
  3   erreur (YAML illisible, schema manquant, ...)
"""

import argparse
import datetime
import os
import sys

EXIT_COMPLETE = 0
EXIT_INCOMPLETE = 1
EXIT_ABSENT = 2
EXIT_ERROR = 3

STATE_COMPLETE = "complete"
STATE_INCOMPLETE = "incomplete"
STATE_ABSENT = "absent"
STATE_INVALID = "invalid"

FORBIDDEN_SCALAR_STARTS = ("&", "*", "!", "|", ">", "[", "{")


class YamlError(Exception):
    """Erreur de syntaxe ou de structure dans un fichier YAML."""

    def __init__(self, message, line=None):
        self.line = line
        if line is not None:
            message = "ligne %d : %s" % (line, message)
        super().__init__(message)


# ============================================================
# Parser YAML (sous-ensemble)
# ============================================================

def _strip_comment(line):
    """Retire les commentaires # hors des chaines quotees."""
    if line.lstrip().startswith("#"):
        return ""

    out = []
    quote = None
    i = 0

    while i < len(line):
        char = line[i]

        if quote is not None:
            out.append(char)
            if quote == '"' and char == "\\" and i + 1 < len(line):
                out.append(line[i + 1])
                i += 2
                continue
            if char == quote:
                quote = None
            i += 1
            continue

        if char in ("'", '"'):
            quote = char
            out.append(char)
            i += 1
            continue

        if char == "#" and (i == 0 or line[i - 1] in " \t"):
            break

        out.append(char)
        i += 1

    return "".join(out).rstrip()


def _significant_lines(text):
    """Transforme le texte en liste mutable de [indentation, contenu, numero]."""
    lines = []
    raw_lines = text.splitlines()

    for num, line in enumerate(raw_lines, start=1):
        leading = line[: len(line) - len(line.lstrip())]

        if "\t" in leading:
            raise YamlError("indentation par tabulation interdite", num)

        stripped = _strip_comment(line)

        if stripped.strip() == "":
            continue

        indent = len(stripped) - len(stripped.lstrip(" "))
        lines.append([indent, stripped.strip(), num])

    return lines


def _parse_scalar(text, num):
    """Parse un scalaire YAML (chaine, nombre, booleen) en valeur Python."""
    text = text.strip()

    if text == "" or text in ("~", "null", "Null", "NULL"):
        return None

    if text[0] in FORBIDDEN_SCALAR_STARTS:
        raise YamlError(
            "construct YAML non pris en charge : %s" % text[:40], num
        )

    if text[0] in ("'", '"'):
        quote = text[0]
        buf = []
        i = 1

        while i < len(text):
            char = text[i]

            if quote == '"' and char == "\\" and i + 1 < len(text):
                buf.append(text[i + 1])
                i += 2
                continue

            if char == quote:
                rest = text[i + 1:].strip()
                if rest:
                    raise YamlError(
                        "texte inattendu apres la chaine quotee : %s" % rest, num
                    )
                return "".join(buf)

            buf.append(char)
            i += 1

        raise YamlError("chaine non terminee (guillemet manquant)", num)

    return text


def _scan_key_end(text):
    """Indice du separateur `:` hors des chaines quotees, sinon -1."""
    quote = None
    i = 0

    while i < len(text):
        char = text[i]

        if quote is not None:
            if quote == '"' and char == "\\":
                i += 2
                continue
            if char == quote:
                quote = None
            i += 1
            continue

        if char in ("'", '"'):
            quote = char
            i += 1
            continue

        if char == ":":
            following = text[i + 1:i + 2]
            if following == "" or following == " ":
                return i

        i += 1

    return -1


def _split_key(text, num):
    """Decoupe une ligne `cle: valeur` -> (cle, valeur | None)."""
    index = _scan_key_end(text)

    if index < 0:
        raise YamlError("ligne attendue sous la forme 'cle: valeur' : %s" % text, num)

    key = text[:index].strip()
    value = text[index + 1:].strip()

    if not key:
        raise YamlError("cle vide", num)

    if key[0] in ("'", '"'):
        key = _parse_scalar(key, num)

    if key in ("~", "null"):
        raise YamlError("cle invalide : %s" % key, num)

    return key, (value if value else None)


def _is_sequence_item(text):
    return text == "-" or text.startswith("- ")


def _is_mapping_start(text):
    return _scan_key_end(text) >= 0


def _parse_map(lines, index, indent):
    result = {}

    while index < len(lines):
        line_indent, text, num = lines[index]

        if line_indent < indent:
            break

        if line_indent > indent:
            raise YamlError("indentation inattendue", num)

        if _is_sequence_item(text):
            raise YamlError("element de liste inattendu dans un mapping", num)

        key, value = _split_key(text, num)

        if key in result:
            raise YamlError("cle dupliquee : %s" % key, num)

        index += 1

        if value is not None:
            result[key] = _parse_scalar(value, num)
            continue

        if index < len(lines) and lines[index][0] > indent:
            child, index = _parse_block(lines, index, lines[index][0])
            result[key] = child
        else:
            result[key] = None

    return result, index


def _parse_sequence(lines, index, indent):
    items = []

    while index < len(lines):
        line_indent, text, num = lines[index]

        if line_indent < indent:
            break

        if line_indent > indent:
            raise YamlError("indentation inattendue", num)

        if not _is_sequence_item(text):
            raise YamlError("ligne attendue sous la forme '- ...'", num)

        rest = text[1:].strip()

        # `-` seul : le bloc de l'item commence sur la ligne suivante.
        if rest == "":
            index += 1
            if index < len(lines) and lines[index][0] > indent:
                child, index = _parse_block(lines, index, lines[index][0])
                items.append(child)
            else:
                items.append(None)
            continue

        # `- cle: valeur` : suite de l'item traitee comme un mapping imbrique.
        if _is_mapping_start(rest):
            offset = len(text) - len(text[1:].lstrip())
            item_indent = indent + offset
            lines[index] = [item_indent, rest, num]
            item, index = _parse_map(lines, index, item_indent)
            items.append(item)
            continue

        items.append(_parse_scalar(rest, num))
        index += 1

    return items, index


def _parse_block(lines, index, indent):
    if _is_sequence_item(lines[index][1]):
        return _parse_sequence(lines, index, indent)
    return _parse_map(lines, index, indent)


def parse_yaml(text):
    """Parse un document YAML (sous-ensemble) -> dictionnaire."""
    lines = _significant_lines(text)

    if not lines:
        return {}

    if lines[0][0] != 0:
        raise YamlError(
            "indentation inattendue en debut de document", lines[0][2]
        )

    value, index = _parse_block(lines, 0, 0)

    if index != len(lines):
        raise YamlError(
            "structure inexploitee (indentation incoherente)", lines[index][2]
        )

    if not isinstance(value, dict):
        raise YamlError("le document racine doit etre une carte YAML")

    return value


def load_yaml_file(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            content = handle.read()
    except OSError as exc:
        raise YamlError("impossible de lire %s : %s" % (path, exc))

    return parse_yaml(content)


# ============================================================
# Validation par chemins
# ============================================================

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
            raise YamlError("la liste '%s' du schema est invalide" % key)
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


# ============================================================
# Sorties
# ============================================================

def print_report(label, required, recommended):
    print("Contexte projet : %s" % label)
    print()

    for path, present in required:
        print("%s %s" % ("✓" if present else "✗", path))

    for path, present in recommended:
        print("%s %s" % ("✓" if present else "⚠", path))

    print()

    missing_required = [p for p, ok in required if not ok]
    missing_recommended = [p for p, ok in recommended if not ok]

    if missing_required:
        print("Contexte projet incomplet.")
    elif missing_recommended:
        print("Contexte projet valide avec avertissements.")
    else:
        print("Contexte projet complet.")


def print_summary(state, missing_required=None, error=None):
    markers = {
        STATE_COMPLETE: "✓ valide",
        STATE_INCOMPLETE: "⚠ incomplet",
        STATE_ABSENT: "✗ absent",
        STATE_INVALID: "✗ invalide",
    }

    print("Contexte projet :")
    print(markers[state])

    if state == STATE_INCOMPLETE:
        for path in missing_required or []:
            print("  - %s" % path)

    if state == STATE_INVALID and error:
        print("  %s" % error)


def write_status_file(path, state, project, missing_required, missing_recommended):
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)

    generated_at = datetime.datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    content = "".join([
        "state=%s\n" % state,
        "project=%s\n" % project,
        "missing_required=%s\n" % ",".join(missing_required),
        "missing_recommended=%s\n" % ",".join(missing_recommended),
        "generated_at=%s\n" % generated_at,
    ])

    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)


# ============================================================
# CLI
# ============================================================

def run(args):
    label = ""
    state = STATE_ABSENT
    missing_required = []
    missing_recommended = []
    error_message = ""
    exit_code = EXIT_ABSENT

    if not os.path.isfile(args.context):
        if args.summary:
            print_summary(state)
        else:
            print("Contexte projet indisponible.")
            print(
                "Le fichier project-context.yaml n'est pas configure "
                "(%s)." % args.context
            )
        exit_code = EXIT_ABSENT
    else:
        try:
            context = load_yaml_file(args.context)
            label = project_label(context, args.context)
            required_paths, recommended_paths = load_schema(args.schema)
            required_results = check_paths(required_paths, context)
            recommended_results = check_paths(recommended_paths, context)

            missing_required = [p for p, ok in required_results if not ok]
            missing_recommended = [p for p, ok in recommended_results if not ok]

            if missing_required:
                state = STATE_INCOMPLETE
                exit_code = EXIT_INCOMPLETE
            else:
                state = STATE_COMPLETE
                exit_code = EXIT_COMPLETE

            if args.summary:
                print_summary(state, missing_required)
            else:
                print_report(label, required_results, recommended_results)
        except YamlError as exc:
            state = STATE_INVALID
            error_message = str(exc)
            exit_code = EXIT_ERROR

            if not args.summary:
                print("Contexte projet illisible.")
                print(error_message)
            else:
                print_summary(state, error=error_message)

    if args.status_file:
        write_status_file(
            args.status_file,
            state,
            label,
            missing_required,
            missing_recommended,
        )

    return exit_code


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Valide le contexte projet OpenCode de maniere deterministe."
    )
    parser.add_argument("--schema", required=True, help="Chemin du schema YAML")
    parser.add_argument(
        "--context", required=True, help="Chemin de project-context.yaml"
    )
    parser.add_argument(
        "--status-file",
        help="Fichier d'etat genere pour l'agent OpenCode",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Affiche uniquement l'etat synthetique",
    )
    args = parser.parse_args(argv)

    try:
        return run(args)
    except YamlError as exc:
        # Schema illisible, entre autres.
        if args.summary:
            print_summary(STATE_INVALID, error=str(exc))
        else:
            print("Contexte projet illisible.")
            print(str(exc))

        if args.status_file:
            write_status_file(args.status_file, STATE_INVALID, "", [], [])

        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
