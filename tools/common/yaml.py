"""Parseur YAML sous-ensemble — source unique du socle.

Sous-ensemble : mappings, séquences (en bloc `- item`), scalaires chaînes,
et **séquences en ligne `[a, "b", c]`** (sans imbrication) — ces dernières
servent notamment aux catalogues `host-commands.yaml` du host-runner.
Les mappings en ligne `{...}`, ancres, alias et blocs `|`/`>` restent
non pris en charge.

Consommateurs : `instance/aliases.py` (registre d'alias de projets) et
`host-runner/src/catalog.py` (catalogue d'alias de commandes hôtes).
"""

# ============================================================
# Parser YAML (sous-ensemble)
# ============================================================

FORBIDDEN_SCALAR_STARTS = ("&", "*", "!", "|", ">", "[", "{")


class YamlError(Exception):
    """Erreur de syntaxe ou de structure dans un fichier YAML."""

    def __init__(self, message, line=None):
        self.line = line
        if line is not None:
            message = "ligne %d : %s" % (line, message)
        super().__init__(message)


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


def _parse_flow_sequence(text, num):
    """Parse une séquence YAML en ligne `[a, "b", c]` (sans imbrication)."""
    inner = text[1:-1]
    if not inner.strip():
        return []

    parts = []
    buf = []
    quote = None
    i = 0

    while i < len(inner):
        char = inner[i]

        if quote is not None:
            if quote == '"' and char == "\\" and i + 1 < len(inner):
                buf.append(char)
                buf.append(inner[i + 1])
                i += 2
                continue
            if char == quote:
                quote = None
                buf.append(char)
                i += 1
                continue
            buf.append(char)
            i += 1
            continue

        if char in ("'", '"'):
            quote = char
            buf.append(char)
            i += 1
            continue

        if char == ",":
            parts.append("".join(buf))
            buf = []
            i += 1
            continue

        if char in "[]{}":
            raise YamlError(
                "imbrication non prise en charge dans une sequence en ligne", num
            )

        buf.append(char)
        i += 1

    if quote is not None:
        raise YamlError("chaine non terminee (guillemet manquant)", num)

    parts.append("".join(buf))

    items = []
    for part in parts:
        item = part.strip()
        if not item:
            raise YamlError("element vide dans une sequence en ligne", num)
        items.append(_parse_scalar(item, num))
    return items


def _parse_scalar(text, num):
    """Parse un scalaire YAML (chaine, nombre, booleen) en valeur Python."""
    text = text.strip()

    if text == "" or text in ("~", "null", "Null", "NULL"):
        return None

    if text.startswith("[") and text.endswith("]"):
        return _parse_flow_sequence(text, num)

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
        raise YamlError("clé invalide : %s" % key, num)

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
