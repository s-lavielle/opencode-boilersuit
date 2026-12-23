"""Providers d'inférence du gabarit (`config/opencode.jsonc`).

Par défaut, le gabarit n'ajoute AUCUNE API d'inférence à la configuration
normale d'OpenCode : la région `providers` reste vide et chacun connecte
ses comptes comme dans OpenCode nu (`/connect`, `opencode auth login`).
`boilersuit provider add` écrit cette région ; les instances créées
ensuite en héritent, les instances existantes gardent leur copie
(`init_project_home` ne l'écrase jamais).

Pourquoi une commande plutôt qu'un fichier édité à la main : les clés sont
toujours référencées par `{env:VAR}` — le gabarit est versionné, jamais de
secret dedans — les blocs de modèles sont répétitifs, et la région
générée se réécrit au marqueur près sans écraser le reste de la config.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

from common.errors import CommandError
from common.paths import CONFIG_TEMPLATE_DIR, PROG
from module_config.jsonc import jsonc_to_json, remove_path, set_path_string
from module_config.regions import ensure_providers_region

# Gabarit du dépôt : cible par défaut de la commande (choix de conception :
# la commande prépare le gabarit, l'installation reste vanilla tant qu'elle
# n'a pas été enrichie).
TEMPLATE_CONFIG = CONFIG_TEMPLATE_DIR / "opencode.jsonc"

ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
ENV_NAME_RE = re.compile(r"^[A-Z_][A-Z0-9_]*$")
MODEL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
MODEL_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._:-]*$")

# Presets : reproduisent des providers connus, surchargeables option par
# option. `required` liste les options que le preset ne fournit pas et qui
# doivent venir de la ligne de commande. Le package du preset `mimo` est
# celui qui tourne dans ce dépôt (`aisdk:@ai-sdk/openai-compatible`) ;
# `@opencode/ai/providers/openai-compatible` convient aussi, via --package.
PRESETS: dict[str, dict] = {
    "mimo": {
        "entry": {
            "name": "MiMo (Token Plan)",
            "package": "aisdk:@ai-sdk/openai-compatible",
            "settings": {
                "baseURL": "https://token-plan-ams.xiaomimimo.com/v1",
                "apiKey": "{env:MIMO_API_KEY}",
            },
            "models": {
                "mimo-v2.6-pro": {
                    "name": "mimo-v2.6-pro",
                    "capabilities": {
                        "tools": True,
                        "input": ["text", "image"],
                        "output": ["text"],
                    },
                    "limit": {"context": 1048576, "output": 131072},
                },
                "mimo-v2.6-flash": {
                    "name": "mimo-v2.6-flash",
                    "capabilities": {
                        "tools": True,
                        "input": ["text", "image"],
                        "output": ["text"],
                    },
                    "limit": {"context": 1048576, "output": 131072},
                },
            },
        },
        "default_model": "mimo/mimo-v2.6-pro",
        "title_model": "mimo/mimo-v2.6-flash",
    },
    "ovhcloud": {
        "entry": {
            "settings": {
                "apiKey": "{env:OVH_AI_ENDPOINTS_ACCESS_TOKEN}",
                "baseURL": "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1",
            },
        },
    },
    "openai-compatible": {
        "entry": {
            "package": "aisdk:@ai-sdk/openai-compatible",
            "settings": {},
            "models": {},
        },
        "required": ("base-url", "models"),
    },
}


@dataclass(frozen=True)
class ProviderSpec:
    """Description d'un provider à écrire dans le gabarit."""

    id: str
    preset: str | None = None
    name: str | None = None
    package: str | None = None
    base_url: str | None = None
    api_key_env: str | None = None
    models: tuple[str, ...] = ()
    default_model: str | None = None
    title_model: str | None = None
    no_default_model: bool = False
    replace: bool = False


@dataclass(frozen=True)
class AddResult:
    id: str
    models: tuple[str, ...]
    default_model: str | None
    title_model: str | None
    api_key_env: str | None
    replaced: bool
    config: Path


@dataclass(frozen=True)
class RemoveResult:
    id: str
    config: Path
    cleared: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProvidersView:
    config: Path
    providers: dict = field(default_factory=dict)
    model: str | None = None
    title_model: str | None = None


# ------------------------------------------------------------- lecture


def read_config(config: Path | None = None) -> tuple[str, dict]:
    config = config or TEMPLATE_CONFIG
    if not config.is_file():
        raise CommandError(f"Gabarit introuvable : {config}")
    text = config.read_text(encoding="utf-8")
    return text, json.loads(jsonc_to_json(text))


def providers_view(config: Path | None = None) -> ProvidersView:
    config = config or TEMPLATE_CONFIG
    _, data = read_config(config)
    return ProvidersView(
        providers=data.get("providers") or {},
        model=data.get("model"),
        title_model=_path_string(data, ("agents", "title", "model")),
        config=config,
    )


def _path_string(data: dict, path: tuple[str, ...]) -> str | None:
    node = data
    for key in path[:-1]:
        node = node.get(key) if isinstance(node, dict) else None
        if node is None:
            return None
    value = node.get(path[-1]) if isinstance(node, dict) else None
    return value if isinstance(value, str) else None


# --------------------------------------------------------------- écriture


def add_provider(spec: ProviderSpec, config: Path | None = None) -> AddResult:
    config = config or TEMPLATE_CONFIG
    entry = _build_entry(spec)
    preset = PRESETS.get(spec.preset or "", {})

    text, data = read_config(config)
    providers = dict(data.get("providers") or {})
    already = spec.id in providers
    if already and not spec.replace:
        raise CommandError(
            f"Provider déjà présent : {spec.id} (retrait d'abord, ou --replace).")
    providers[spec.id] = entry

    default_model = _default_of(spec, "default_model", preset)
    title_model = _default_of(spec, "title_model", preset)

    text = ensure_providers_region(text, providers)
    if default_model:
        text = set_path_string(text, ("model",), default_model)
    if title_model:
        text = set_path_string(text, ("agents", "title", "model"), title_model)
    config.write_text(text, encoding="utf-8")

    return AddResult(
        id=spec.id,
        models=tuple(entry.get("models", {})),
        default_model=default_model,
        title_model=title_model,
        api_key_env=_env_of(entry),
        replaced=already and spec.replace,
        config=config,
    )


def _env_of(entry: dict) -> str | None:
    """Variable d'environnement portée par la clé de l'entrée, si elle existe."""
    key = (entry.get("settings") or {}).get("apiKey")
    match = re.fullmatch(r"\{env:([A-Z_][A-Z0-9_]*)\}", key or "")
    return match.group(1) if match else None


def remove_provider(provider_id: str, config: Path | None = None) -> RemoveResult:
    config = config or TEMPLATE_CONFIG
    text, data = read_config(config)
    providers = dict(data.get("providers") or {})
    if provider_id not in providers:
        raise CommandError(f"Provider inconnu : {provider_id}")
    providers.pop(provider_id)

    text = ensure_providers_region(text, providers)
    cleared: list[str] = []
    for path, label in ((("model",), "model"),
                        (("agents", "title", "model"), "agents.title.model")):
        value = _path_string(data, path)
        if value and value.startswith(f"{provider_id}/"):
            text = remove_path(text, path)
            cleared.append(label)
    config.write_text(text, encoding="utf-8")
    return RemoveResult(id=provider_id, cleared=tuple(cleared), config=config)


def _default_of(spec: ProviderSpec, attr: str, preset: dict) -> str | None:
    """Défaut explicite > aucun (demandé) > défaut du preset."""
    explicit = getattr(spec, attr)
    if explicit is not None:
        _check_model_ref(explicit)
        return explicit
    if spec.no_default_model:
        return None
    value = preset.get(attr)
    if value:
        _check_model_ref(value)
    return value


# ---------------------------------------------------- construction d'entrée


def _build_entry(spec: ProviderSpec) -> dict:
    if not ID_RE.match(spec.id):
        raise CommandError(
            f"Identifiant invalide : {spec.id!r} (minuscules, chiffres, "
            "'.', '_', '-' — ex. mimo, ovhcloud, ma-passerelle).")
    if spec.preset and spec.preset not in PRESETS:
        raise CommandError(
            f"Preset inconnu : {spec.preset} (disponibles : "
            f"{', '.join(sorted(PRESETS))}).")

    preset = PRESETS.get(spec.preset or "")
    entry = deepcopy(preset["entry"]) if preset else {}
    if spec.name:
        entry["name"] = spec.name
    if spec.package:
        entry["package"] = spec.package

    settings = entry.setdefault("settings", {})
    if spec.base_url:
        settings["baseURL"] = spec.base_url
    if spec.api_key_env is not None:
        if not ENV_NAME_RE.match(spec.api_key_env):
            raise CommandError(
                f"Nom de variable invalide : {spec.api_key_env!r} "
                "(majuscules, chiffres et _ — ex. MIMO_API_KEY).")
        settings["apiKey"] = f"{{env:{spec.api_key_env}}}"
    if not settings:
        entry.pop("settings", None)

    models = entry.setdefault("models", {})
    for model_id in spec.models:
        if not MODEL_ID_RE.match(model_id):
            raise CommandError(f"Identifiant de modèle invalide : {model_id!r}.")
        models.setdefault(model_id, {})
    if not models:
        entry.pop("models", None)

    missing = []
    if spec.preset == "openai-compatible":
        if not spec.base_url:
            missing.append("--base-url")
        if not spec.models:
            missing.append("--model")
    if missing:
        raise CommandError(
            f"Le preset {spec.preset} exige : {', '.join(missing)}.")
    if not entry:
        raise CommandError(
            "Provider vide : donner --preset, ou au moins --base-url, "
            "--model, --package ou --name.")
    return entry


def _check_model_ref(value: str) -> None:
    if not MODEL_REF_RE.match(value):
        raise CommandError(
            f"Référence de modèle invalide : {value!r} "
            "(forme attendue : fournisseur/modèle, ex. mimo/mimo-v2.6-pro).")


def usage() -> str:
    return (f"{PROG} provider list | add <id> [--preset …] [--base-url …] "
            "--api-key-env … [--model …]… | remove <id>")
