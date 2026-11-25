"""Édition ciblée de `project-settings.yaml` : valeurs et mise en sommeil.

Deux gestes sur un document **rédigé** (jamais de re-dump : commentaires,
ordre et forme préservés) :

- **remplacer une valeur scalaire** repérée par son chemin pointé
  (`urls.local`) — un chemin absent ou pointant sur un bloc n'est pas
  écrit (`scalar_line` renvoie None) ;
- **mettre en sommeil / réveiller** : la valeur d'un fragment désactivé
  est commentée en place avec un marqueur daté **et son chemin** :

      # [retiré 2026-11-22 repository.gitlab.url]   url: "https://…"

  la ligne d'origine est capturée **verbatim** (indentation comprise) :
  invisible pour le parseur (aucune collision de schéma), la valeur
  reste à sa place structurelle (aucune réassociation, même pour les
  champs dispersés dans les listes comme `people.*.gitlab_username`).
  Réveiller = retirer le préfixe : le format est réversible au
  caractère près. Les lignes de suite d'un bloc portent le marqueur
  sans chemin (`# [retiré <date>] …`).

Pourquoi le commentaire et non un préfixe `_` ou une réserve latérale :
un `_` crée une propriété inconnue (schéma strict) et ne s'applique pas
aux listes ; une réserve sort la valeur de sa place structurelle et
demande de la réassocier (par index ou par identité — fragile).
"""

from __future__ import annotations

import re

from .yaml import (
    YamlError,
    _is_sequence_item,
    _parse_scalar,
    _scan_key_end,
    _split_key,
    _strip_comment,
)

# Marqueur : date obligatoire, chemin optionnel (absent = suite de bloc).
# « retiré » est la forme historique (2026-11-22), « désactivée » la forme
# courante (vocabulaire retenu le 2026-11-23) — les deux sont lues.
DORMANT_RE = re.compile(
    r"^# \[(?:retiré|désactivée) (\d{4}-\d{2}-\d{2})(?: ([^\]]+))?\] (.*)$")


def quote_scalar(value: str) -> str:
    """Scalaire doublement quoté, échappements minimaux (reliable par yaml.py)."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def dormant_line(raw: str):
    """(date, chemin|None, ligne d'origine) d'une ligne en sommeil, None sinon."""
    match = DORMANT_RE.match(raw)
    if not match:
        return None
    date, path, original = match.groups()
    return date, path, original


def _original(raw: str) -> str:
    """Ligne d'origine (capturée si en sommeil, la ligne sinon)."""
    entry = dormant_line(raw)
    return entry[2] if entry else raw


# ============================================================
# Vue structurelle (arbre de lignes, sommeil compris)
# ============================================================


class Node:
    """Ligne de l'arbre : clé/valeur, enfants, sommeil."""

    def __init__(self, num, indent, content, dormant, parent=None):
        self.num = num            # numéro de ligne (1-based) dans le texte
        self.indent = indent
        self.content = content    # contenu sans commentaire ni indentation
        self.dormant = dormant
        self.parent = parent
        self.seq_item = _is_sequence_item(content)
        self.key = None
        self.value = None         # texte du scalaire, None si bloc
        self.children: list[Node] = []
        text = content[1:].strip() if self.seq_item else content
        if self.seq_item and _scan_key_end(text) < 0:
            return                # item scalaire nu (`- valeur`)
        try:
            self.key, self.value = _split_key(text, num)
        except YamlError:
            pass

    def scalar(self) -> bool:
        return self.value is not None and not self.children

    def leaf_key(self) -> bool:
        """Feuille éditable : une clé sans bloc enfant (valeur ou vide)."""
        return self.key is not None and not self.children


def _view(text: str):
    """Lignes significatives : (indent, contenu, numéro, sommeil).

    Les lignes commentées avec le marqueur `[retiré …]` participent à la
    structure (contenu capturé verbatim) ; les autres commentaires
    restent invisibles, comme dans le parseur YAML.
    """
    lines = []
    for num, raw in enumerate(text.split("\n"), start=1):
        entry = dormant_line(raw)
        if entry is not None:
            captured = entry[2]
            if not captured.strip():
                continue
            indent = len(captured) - len(captured.lstrip())
            lines.append((indent, captured.strip(), num, True))
            continue
        stripped = _strip_comment(raw)
        if not stripped.strip():
            continue
        leading = raw[: len(raw) - len(raw.lstrip())]
        if "\t" in leading:
            raise YamlError("indentation par tabulation interdite", num)
        indent = len(stripped) - len(stripped.lstrip(" "))
        lines.append((indent, stripped.strip(), num, False))
    return lines


def _logical(indent, content, num, dormant):
    """Nœuds logiques d'une ligne : un item `- clé: …` en porte deux.

    Le conteneur (item de liste) et la clé qu'il affiche — les autres
    clés de l'item sont ses frères de niveau, comme dans le parseur YAML
    (`_parse_sequence` recadre `- clé: valeur` sur le niveau de
    mapping). Sans quoi la clé affichée « avalerait » les autres clés
    dans son span.
    """
    if _is_sequence_item(content):
        container = Node(num, indent, content, dormant)
        rest = content[1:].strip()
        if _scan_key_end(rest) >= 0:
            offset = len(content) - len(content[1:].lstrip())
            container.key = None
            container.value = None
            return [container, Node(num, indent + offset, rest, dormant)]
        return [container]
    return [Node(num, indent, content, dormant)]


def _tree(text: str) -> list[Node]:
    """Arbre des lignes (ordre et structure du fichier)."""
    root: list[Node] = []
    stack: list[tuple[int, list[Node], Node | None]] = [(-1, root, None)]
    for indent, content, num, dormant in _view(text):
        for node in _logical(indent, content, num, dormant):
            while stack and stack[-1][0] >= node.indent:
                stack.pop()
            node.parent = stack[-1][2]
            stack[-1][1].append(node)
            stack.append((node.indent, node.children, node))
    return root


def _find(nodes: list[Node], segments: list[str]) -> list[Node]:
    """Tous les nœuds correspondant au chemin — les listes se parcourent.

    `people.gitlab_username` retrouve le champ dans **chaque**
    intervenant : les clés d'un item de liste sont les enfants de son
    conteneur (voir `_logical`).
    """
    if not segments:
        return []
    found: list[Node] = []
    segment, rest = segments[0], segments[1:]
    for node in nodes:
        if node.seq_item:
            found.extend(_find(node.children, segments))
            continue
        if node.key == segment:
            if not rest:
                found.append(node)
            elif node.value is None:
                found.extend(_find(node.children, rest))
            # sinon : parent scalaire, jamais d'enfant
    return found


def find_nodes(text: str, path: str) -> list[Node]:
    """Nœuds du chemin, [] si absent ou illisible."""
    try:
        return _find(_tree(text), path.split("."))
    except YamlError:
        return []


def _span(node: Node) -> list[int]:
    """Numéros de ligne du nœud : sa ligne puis toute sa descendance."""
    nums = [node.num]
    for child in node.children:
        nums.extend(_span(child))
    return sorted(set(nums))


# ============================================================
# Valeurs scalaires
# ============================================================


def scalar_line(text: str, path: str) -> int | None:
    """Ligne de la feuille unique `path`, None sinon (bloc, absent,
    ou plusieurs occurrences dans une liste)."""
    nodes = [n for n in find_nodes(text, path) if n.leaf_key()]
    return nodes[0].num if len(nodes) == 1 else None


def set_scalar(text: str, path: str, value: str) -> tuple[str, bool]:
    """(nouveau texte, écrit) — remplace la valeur scalaire de `path`.

    Écrit aussi **depuis** le sommeil : la ligne marquée est remplacée
    par la ligne d'origine portant la nouvelle valeur (réveillée).
    Une écriture ambiguë (plusieurs occurrences dans une liste) est
    refusée.
    """
    nodes = [n for n in find_nodes(text, path) if n.leaf_key()]
    if len(nodes) != 1:
        return text, False
    node = nodes[0]
    raw_lines = text.split("\n")
    original = _original(raw_lines[node.num - 1])
    indent = len(original) - len(original.lstrip())
    content = _strip_comment(original).strip()
    colon = _scan_key_end(content)
    head = original[: indent + colon + 1]      # « clé: » sans valeur
    tail = original[indent + len(content):]    # espaces + commentaire éventuel
    raw_lines[node.num - 1] = f"{head} {quote_scalar(value)}{tail}"
    return "\n".join(raw_lines), True


# ============================================================
# Mise en sommeil / réveil
# ============================================================


def retire(text: str, path: str, date: str) -> tuple[str, int]:
    """Met en sommeil les valeurs du chemin : (nouveau texte, nombre).

    Chaque nœud trouvé (y compris un champ par intervenant dans une
    liste) est commenté avec le marqueur daté et son chemin ; son bloc
    éventuel suit (marqueur sans chemin). Une clé portée sur la ligne
    d'un item de liste (`- name: …`) n'est jamais commentée : cette
    ligne est l'item lui-même, la commenter ferait disparaître l'item et
    casserait la liste — le bloc parent couvre ce cas.
    """
    raw_lines = text.split("\n")
    count = 0
    for node in find_nodes(text, path):
        if _is_sequence_item(_original(raw_lines[node.num - 1]).strip()):
            continue
        for index, num in enumerate(_span(node)):
            if index == 0:
                mark = f"# [désactivée {date} {path}] "
            else:
                mark = f"# [désactivée {date}] "
            raw_lines[num - 1] = mark + _original(raw_lines[num - 1])
            count += 1
    return "\n".join(raw_lines), count


def restore(text: str, path: str, num: int | None = None) -> tuple[str, int]:
    """Réveille les valeurs en sommeil du chemin : (nouveau texte, nombre).

    `num` limite à l'unité dont la ligne d'entête est ce numéro (choix
    unité par unité) ; sinon toutes les unités du chemin.
    """
    raw_lines = text.split("\n")
    count = 0
    for node in find_nodes(text, path):
        if not node.dormant:
            continue
        if num is not None and node.num != num:
            continue
        for line in _span(node):
            entry = dormant_line(raw_lines[line - 1])
            if entry is not None:
                raw_lines[line - 1] = entry[2]
                count += 1
    return "\n".join(raw_lines), count
