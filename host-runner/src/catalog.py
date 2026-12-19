"""Catalogue d'alias de commandes hôtes (commandes déclaratives).

Un alias nomme une commande et ses paramètres autorisés : l'agent fournit
des valeurs de paramètres, jamais une ligne de commande libre. Les
commandes sont des **données** (fichiers YAML) faciles à ajouter ou à
retirer — pas du code figé :

- `host-commands.yaml` et `host-commands.d/*.yaml` à la racine du projet
  (édités par l'humain) ;
- le socle livré dans `host-runner/commands/*.yaml` (voir builtin.py et
  sources.py) ;
- une entrée `commands: {<nom>: {disabled: true}}` **retire** une
  commande (y compris celle du socle) ;
- la dernière définition d'un nom l'emporte (projet après socle,
  `host-commands.d/` après `host-commands.yaml`).

Règles validées à la construction (refus total en cas d'erreur, jamais
d'exécution partielle) :

- `argv` est une LISTE exécutée sans shell ; un placeholder `{nom}` doit
  être un élément entier (la valeur devient un seul argument, aucune
  re-tokenisation) ; les éléments littéraux ne contiennent ni `{` ni `}` ;
- chaque paramètre déclare `enum` OU `pattern` (regexp ancrée, fullmatch),
  éventuellement `required`/`default` (valeur par défaut conforme au
  validateur) ; `required` vaut vrai par défaut ;
- un placeholder apparaît au moins une fois dans `argv` et tout paramètre
  déclaré y apparaît (sinon il ne serait jamais reconduit) ;
- `flag: --option` fait passer la valeur en option (`--option <valeur>`) ;
- `requires_lock: true` exige le jeton du verrou de test (webtest) ;
- `timeout` est borné (1..600 s, défaut 60) ;
- `relay: <canal>` route l'exécution par un canal de relais
  (`host-runner/relays/<canal>.py`, ex. `host` = exécution sur l'hôte,
  `url` = ouverture d'URL) : le canal valide alors la forme de `argv` ;
  sans `relay`, la commande s'exécute localement et le binaire (`argv[0]`)
  doit être un chemin absolu existant ou un nom résolu dans le PATH
  (contrôlé au chargement du fichier) ;
- le nom d'alias suit `^[a-z0-9][a-z0-9._-]*$` ; le préfixe `boilersuit.`
  est réservé au socle (sources.py) — un projet peut redéfinir ou retirer
  une commande du socle, pas en créer une nouvelle.

Les paramètres marqués `internal` (`internal: true` — ex. `{project}`)
sont remplis par le serveur depuis la racine enregistrée du projet —
jamais par l'agent. Le parseur YAML est celui de
`tools/project_settings/yaml.py` (sous-ensemble, source unique) : les
placeholders doivent être entre guillemets.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from project_settings.yaml import YamlError, parse_yaml  # noqa: E402

CATALOG_FILENAME = "host-commands.yaml"
# Commandes relais du projet, un fichier par commande (même format).
PROJECT_COMMANDS_DIRNAME = "host-commands.d"

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
PARAM_RE = re.compile(r"^[a-z][a-z0-9_]*$")
PLACEHOLDER_RE = re.compile(r"^\{([a-z][a-z0-9_]*)\}$")
FLAG_RE = re.compile(r"^--[a-z0-9-]+$")
RELAY_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")

# Canaux de relais : `host-runner/relays/<canal>.py`, découvrables —
# un canal ajouté devient référençable par `relay: <canal>` sans autre code.
RELAYS_DIR = REPO_ROOT / "host-runner" / "relays"

TIMEOUT_MIN = 1
TIMEOUT_MAX = 600
TIMEOUT_DEFAULT = 60

ALIAS_KEYS = {"description", "argv", "params", "requires_lock", "timeout", "relay"}
PARAM_KEYS = {"description", "required", "default", "enum", "pattern", "flag", "internal"}
TOP_KEYS = {"version", "commands"}


class CatalogError(Exception):
    """Catalogue invalide : refus total, jamais d'exécution partielle."""


@dataclass(frozen=True)
class Param:
    name: str
    description: str
    required: bool
    default: str | None
    enum: tuple[str, ...] | None
    pattern: re.Pattern | None
    flag: str | None
    internal: bool

    def validate(self, value: str) -> str:
        """Valide une valeur de paramètre (enum ou regexp ancrée)."""
        if self.enum is not None and value not in self.enum:
            raise CatalogError(
                f"paramètre {self.name} : {value!r} hors des valeurs autorisées "
                f"({', '.join(self.enum)})"
            )
        if self.pattern is not None and self.pattern.fullmatch(value) is None:
            raise CatalogError(
                f"paramètre {self.name} : {value!r} ne correspond pas au format attendu"
            )
        return value


@dataclass(frozen=True)
class Alias:
    name: str
    description: str
    argv: tuple[str, ...]
    params: dict[str, Param]
    requires_lock: bool
    timeout: int
    relay: str | None

    @property
    def binary(self) -> str:
        return self.argv[0]


def _as_bool(value, where: str) -> bool:
    # Le parseur YAML sous-ensemble rend les scalaires en texte.
    if isinstance(value, bool):
        return value
    if value in ("true", "True"):
        return True
    if value in ("false", "False") or value is None:
        return False
    raise CatalogError(f"{where} : booléen attendu (true/false), reçu {value!r}")


def _check_keys(spec: dict, allowed: set[str], where: str) -> None:
    unknown = set(spec) - allowed
    if unknown:
        raise CatalogError(f"{where} : clés inconnues : {', '.join(sorted(unknown))}")


def _placeholders(argv: tuple[str, ...], where: str) -> list[str]:
    names = []
    for element in argv:
        if "{" not in element and "}" not in element:
            continue
        match = PLACEHOLDER_RE.fullmatch(element)
        if match is None:
            raise CatalogError(
                f"{where} : placeholder partiel dans {element!r} — un placeholder "
                "doit être un élément entier de argv (ex. \"{service}\")"
            )
        names.append(match.group(1))
    return names


def load_relay(name: str):
    """Charge un canal de relais (`host-runner/relays/<nom>.py`).

    Découvert par simple dépôt de fichier : le module expose
    `request(argv, timeout) -> (ok, detail)` et peut exposer
    `check_argv(argv)` pour valider la forme de argv au chargement.
    Rechargé à chaque appel : un canal ajouté ou corrigé est pris en
    compte sans redémarrage du serveur.
    """
    if not RELAY_NAME_RE.fullmatch(name or ""):
        raise CatalogError(f"canal de relais invalide : {name!r}")

    path = RELAYS_DIR / f"{name}.py"

    if not path.is_file():
        raise CatalogError(f"canal de relais inconnu : {name} (attendu : {path})")

    spec = importlib.util.spec_from_file_location(f"hostrelay_canal_{name}", path)
    module = importlib.util.module_from_spec(spec)

    try:
        spec.loader.exec_module(module)
    except Exception as exc:
        raise CatalogError(f"canal de relais {name} : chargement impossible ({exc})") from exc

    if not callable(getattr(module, "request", None)):
        raise CatalogError(f"canal de relais {name} : fonction request() absente")

    return module


def check_relay_argv(relay: str, argv: tuple[str, ...], where: str) -> None:
    """Valide la forme de argv auprès du canal (`check_argv` optionnel)."""
    check = getattr(load_relay(relay), "check_argv", None)

    if check is None:
        return

    try:
        check(list(argv))
    except CatalogError:
        raise
    except Exception as exc:
        raise CatalogError(f"{where} : canal {relay} refuse argv ({exc})") from exc


def build_alias(
    name: str,
    spec: dict,
    *,
    internal: tuple[str, ...] = (),
    check_binary: bool = False,
) -> Alias:
    """Construit et valide un alias (source unique : catalogues et builtin)."""
    where = f"commande {name}"

    if not NAME_RE.fullmatch(name or ""):
        raise CatalogError(f"nom d'alias invalide : {name!r}")
    if not isinstance(spec, dict):
        raise CatalogError(f"{where} : description de commande attendue (mapping)")

    _check_keys(spec, ALIAS_KEYS, where)

    raw_relay = spec.get("relay")
    relay = None

    if raw_relay is not None:
        relay = str(raw_relay)
        if not RELAY_NAME_RE.fullmatch(relay):
            raise CatalogError(f"{where} : nom de canal de relais invalide : {raw_relay!r}")

    description = spec.get("description")
    if not isinstance(description, str) or not description.strip():
        raise CatalogError(f"{where} : description obligatoire (texte non vide)")

    raw_argv = spec.get("argv")
    if not isinstance(raw_argv, list) or not raw_argv:
        raise CatalogError(f"{where} : argv obligatoire (liste non vide)")
    for element in raw_argv:
        if not isinstance(element, str) or not element:
            raise CatalogError(f"{where} : éléments de argv = chaînes non vides")

    argv = tuple(raw_argv)
    if relay is None and (
        PLACEHOLDER_RE.fullmatch(argv[0] or "") is not None
        or "{" in argv[0]
        or "}" in argv[0]
    ):
        raise CatalogError(f"{where} : argv[0] (binaire) ne peut pas être un placeholder")

    raw_params = spec.get("params") or {}
    if not isinstance(raw_params, dict):
        raise CatalogError(f"{where} : params = mapping nom → paramètre")

    params: dict[str, Param] = {}

    for param_name, param_spec in raw_params.items():
        param_where = f"{where}, paramètre {param_name}"

        if not PARAM_RE.fullmatch(str(param_name) or ""):
            raise CatalogError(f"{param_where} : nom de paramètre invalide")
        if not isinstance(param_spec, dict):
            raise CatalogError(f"{param_where} : description de paramètre attendue (mapping)")

        _check_keys(param_spec, PARAM_KEYS, param_where)

        param_description = param_spec.get("description") or ""
        if not isinstance(param_description, str):
            raise CatalogError(f"{param_where} : description = texte")

        enum_raw = param_spec.get("enum")
        pattern_raw = param_spec.get("pattern")

        if (enum_raw is None) == (pattern_raw is None):
            raise CatalogError(f"{param_where} : déclarer enum OU pattern (un seul)")

        enum = None
        pattern = None

        if enum_raw is not None:
            if (
                not isinstance(enum_raw, list)
                or not enum_raw
                or any(not isinstance(v, str) or not v for v in enum_raw)
            ):
                raise CatalogError(f"{param_where} : enum = liste de chaînes non vides")
            if len(set(enum_raw)) != len(enum_raw):
                raise CatalogError(f"{param_where} : enum contient des doublons")
            enum = tuple(enum_raw)
        else:
            if not isinstance(pattern_raw, str) or not pattern_raw:
                raise CatalogError(f"{param_where} : pattern = expression régulière")
            try:
                pattern = re.compile(pattern_raw)
            except re.error as exc:
                raise CatalogError(f"{param_where} : regexp invalide ({exc})") from exc

        default = param_spec.get("default")
        if default is not None and not isinstance(default, str):
            raise CatalogError(f"{param_where} : default = chaîne (guillemets requis)")
        if default is not None:
            validator = Param(
                name=param_name,
                description=param_description,
                required=False,
                default=None,
                enum=enum,
                pattern=pattern,
                flag=None,
                internal=False,
            )
            validator.validate(default)

        required = _as_bool(param_spec.get("required"), param_where)
        if param_spec.get("required") is None:
            required = default is None
        if required and default is not None:
            raise CatalogError(
                f"{param_where} : required et default s'excluent (un paramètre "
                "obligatoire n'a pas de valeur par défaut)"
            )

        flag = param_spec.get("flag")
        if flag is not None and (not isinstance(flag, str) or not FLAG_RE.fullmatch(flag)):
            raise CatalogError(f"{param_where} : flag = option longue (ex. --base)")

        params[param_name] = Param(
            name=param_name,
            description=param_description.strip(),
            required=required,
            default=default,
            enum=enum,
            pattern=pattern,
            flag=flag,
            internal=param_name in internal
            or _as_bool(param_spec.get("internal"), param_where),
        )

    for param_name in internal:
        if param_name not in params:
            raise CatalogError(f"{where} : paramètre interne {param_name!r} non déclaré")

    used = _placeholders(argv, where)
    for placeholder in used:
        if placeholder not in params:
            raise CatalogError(
                f"{where} : placeholder {{{placeholder}}} sans paramètre déclaré"
            )
    for param_name in params:
        if param_name not in used:
            raise CatalogError(
                f"{where} : paramètre {param_name!r} déclaré mais absent de argv"
            )

    raw_lock = _as_bool(spec.get("requires_lock"), where)

    timeout_raw = spec.get("timeout")
    # Le parseur YAML sous-ensemble rend les scalaires en texte.
    if isinstance(timeout_raw, bool):
        raise CatalogError(f"{where} : timeout = nombre de secondes")
    if timeout_raw is None:
        timeout = TIMEOUT_DEFAULT
    elif isinstance(timeout_raw, int):
        timeout = timeout_raw
    elif isinstance(timeout_raw, str) and timeout_raw.isdigit():
        timeout = int(timeout_raw)
    else:
        raise CatalogError(f"{where} : timeout = nombre de secondes")
    if not TIMEOUT_MIN <= timeout <= TIMEOUT_MAX:
        raise CatalogError(
            f"{where} : timeout hors bornes ({TIMEOUT_MIN}..{TIMEOUT_MAX} s)"
        )

    alias = Alias(
        name=name,
        description=description.strip(),
        argv=argv,
        params=params,
        requires_lock=raw_lock,
        timeout=timeout,
        relay=relay,
    )

    if relay is not None:
        check_relay_argv(relay, argv, where)
    elif check_binary:
        check_binary_path(alias)

    return alias


def check_binary_path(alias: Alias) -> None:
    """Le binaire doit exister : chemin absolu ou nom résolu dans le PATH."""
    binary = alias.binary

    if binary.startswith("/"):
        if not Path(binary).exists():
            raise CatalogError(
                f"commande {alias.name} : binaire introuvable : {binary}"
            )
        return

    if shutil.which(binary) is None:
        raise CatalogError(
            f"commande {alias.name} : binaire introuvable dans le PATH : {binary}"
        )


def parse_catalog(
    text: str, *, origin: str = CATALOG_FILENAME
) -> dict[str, Alias | None]:
    """Valide un catalogue (texte YAML) et retourne ses entrées par nom.

    Une entrée `{disabled: true}` (seule) vaut **retrait** de la commande
    et se note `None` : la fusion des sources (sources.py) l'applique en
    dernier ressort, y compris sur une commande du socle.
    """
    try:
        data = parse_yaml(text)
    except YamlError as exc:
        raise CatalogError(f"{origin} : YAML invalide ({exc})") from exc

    if data is None:
        return {}
    if not isinstance(data, dict):
        raise CatalogError(f"{origin} : mapping attendu en tête du fichier")

    _check_keys(data, TOP_KEYS, origin)

    version = data.get("version")
    if version != "1":
        raise CatalogError(f"{origin} : version 1 attendue, reçue {version!r}")

    raw_commands = data.get("commands") or {}
    if not isinstance(raw_commands, dict):
        raise CatalogError(f"{origin} : commands = mapping nom → commande")

    aliases: dict[str, Alias | None] = {}

    for name, spec in raw_commands.items():
        name = str(name)
        where = f"{origin} : commande {name}"

        if isinstance(spec, dict) and "disabled" in spec:
            if set(spec) != {"disabled"} or not _as_bool(spec.get("disabled"), where):
                raise CatalogError(
                    f"{where} : un retrait s'écrit `disabled: true` seul"
                )
            aliases[name] = None
            continue

        try:
            aliases[name] = build_alias(name, spec)
        except CatalogError as exc:
            raise CatalogError(f"{origin} : {exc}") from exc

    return aliases


def load_command_file(path: Path) -> dict[str, Alias | None]:
    """Charge un fichier de commandes (absent → {})."""
    path = Path(path)

    if not path.is_file():
        return {}

    aliases = parse_catalog(path.read_text(encoding="utf-8"), origin=path.name)

    for alias in aliases.values():
        if alias is not None and alias.relay is None:
            check_binary_path(alias)

    return aliases


def load_command_dir(path: Path) -> dict[str, Alias | None]:
    """Charge `<path>/*.yaml` (ordre alphabétique, les derniers l'emportent)."""
    path = Path(path)

    if not path.is_dir():
        return {}

    aliases: dict[str, Alias | None] = {}

    for file in sorted(path.glob("*.yaml")):
        aliases.update(load_command_file(file))

    return aliases


def load_project_commands(root: Path) -> dict[str, Alias | None]:
    """Commandes déclarées par le projet : `host-commands.yaml` puis
    `host-commands.d/*.yaml` (les derniers l'emportent)."""
    root = Path(root)
    aliases = load_command_file(root / CATALOG_FILENAME)
    aliases.update(load_command_dir(root / PROJECT_COMMANDS_DIRNAME))
    return aliases
