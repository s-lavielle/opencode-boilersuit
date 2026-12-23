"""Commande `provider` : API d'inférence du gabarit `config/opencode.jsonc`.

Syntaxe :
  provider list
  provider add <id> [--preset mimo|ovhcloud|openai-compatible]
               [--name <nom>] [--base-url <url>] [--api-key-env <VAR>]
               [--package <pkg>] [--model <id>]…
               [--default-model <fournisseur/modèle>]
               [--title-model <fournisseur/modèle>]
               [--no-default-model] [--replace]
  provider remove <id>

Le gabarit n'embarque AUCUNE API d'inférence par défaut : la configuration
reste celle normale d'OpenCode. Cette commande écrit la clé `providers` du
gabarit (la **base** de la résolution) — puis résout aussitôt la
configuration de toutes les instances enregistrées, qui en héritent.
Les clés sont toujours référencées par {env:VAR}, jamais écrites en clair.
"""

from __future__ import annotations

from pathlib import Path

from common.console import info, success, warn
from common.errors import CommandError
from common.paths import ENV_DIR, PROG
from provider_config import (
    PRESETS,
    ProviderSpec,
    add_provider,
    providers_view,
    remove_provider,
    usage,
)

_USAGE = (
    f"Usage : {PROG} provider list\n"
    f"        {PROG} provider add <id> [--preset mimo|ovhcloud|openai-compatible]\n"
    "                     [--name <nom>] [--base-url <url>] [--api-key-env <VAR>]\n"
    "                     [--package <pkg>] [--model <id>]…\n"
    "                     [--default-model <fournisseur/modèle>]\n"
    "                     [--title-model <fournisseur/modèle>]\n"
    "                     [--no-default-model] [--replace]\n"
    f"        {PROG} provider remove <id>"
)


def cmd_provider(args: list[str]) -> int:
    action = args[0] if args else ""
    rest = args[1:]

    if action == "list" and not rest:
        return _list()
    if action == "add":
        return _add(rest)
    if action == "remove":
        return _remove(rest)
    raise CommandError(_USAGE)


def _list() -> int:
    view = providers_view()
    info(f"Gabarit : {view.config}")
    if not view.providers:
        info("Aucune API d'inférence : installation vanilla "
             "(comptes reliés par /connect ou `opencode auth login`).")
    for provider_id, entry in sorted(view.providers.items()):
        name = entry.get("name")
        base = (entry.get("settings") or {}).get("baseURL")
        models = sorted(entry.get("models") or {})
        line = f"{provider_id}" + (f" — {name}" if name else "")
        if base:
            line += f" — {base}"
        print(line)
        if models:
            print(f"  modèles : {', '.join(models)}")
    if view.model:
        print(f"modèle par défaut : {view.model}")
    if view.title_model:
        print(f"modèle de titres  : {view.title_model}")
    return 0


def _add(rest: list[str]) -> int:
    options = {
        "preset": None, "name": None, "base_url": None, "api_key_env": None,
        "package": None, "default_model": None, "title_model": None,
    }
    models: list[str] = []
    no_default_model = False
    replace = False
    provider_id = ""

    flags = {"--preset": "preset", "--name": "name", "--base-url": "base_url",
             "--api-key-env": "api_key_env", "--package": "package",
             "--default-model": "default_model", "--title-model": "title_model"}
    it = iter(rest)
    for token in it:
        if token in flags:
            value = next(it, None)
            if value is None:
                raise CommandError(f"{token} exige une valeur.")
            options[flags[token]] = value
        elif token == "--model":
            value = next(it, None)
            if value is None:
                raise CommandError("--model exige un identifiant de modèle.")
            models.append(value)
        elif token == "--no-default-model":
            no_default_model = True
        elif token == "--replace":
            replace = True
        elif token.startswith("--"):
            raise CommandError(f"Option inconnue : {token}\n{_USAGE}")
        elif not provider_id:
            provider_id = token
        else:
            raise CommandError(f"Argument inattendu : {token}\n{_USAGE}")
    if not provider_id:
        raise CommandError(_USAGE)

    spec = ProviderSpec(
        id=provider_id,
        preset=options["preset"],
        name=options["name"],
        package=options["package"],
        base_url=options["base_url"],
        api_key_env=options["api_key_env"],
        models=tuple(models),
        default_model=options["default_model"],
        title_model=options["title_model"],
        no_default_model=no_default_model,
        replace=replace,
    )
    result = add_provider(spec)
    verb = "remplacé" if result.replaced else "ajouté"
    success(f"Provider {verb} : {result.id} (gabarit : {result.config})")
    if result.models:
        info(f"Modèles déclarés : {', '.join(result.models)}")
    if result.default_model:
        info(f"Modèle par défaut : {result.default_model}")
    if result.title_model:
        info(f"Modèle de titres : {result.title_model}")
    if not result.api_key_env:
        warn("Aucune clé déclarée : prévoir la variable d'environnement du "
             "provider (INSTALL.md § 1.3), ou relier le compte avec /connect.")
    _resolve_instances()
    return 0


def _remove(rest: list[str]) -> int:
    if len(rest) != 1 or rest[0].startswith("--"):
        raise CommandError(_USAGE)
    result = remove_provider(rest[0])
    success(f"Provider retiré : {result.id} (gabarit : {result.config})")
    for label in result.cleared:
        info(f"Défaut nettoyé : {label} référençait {result.id}/…")
    _resolve_instances()
    return 0


def _resolve_instances() -> None:
    """Résout la configuration de toutes les instances enregistrées.

    Un changement de gabarit (provider) est un changement d'état : les
    artefacts des instances sont résolus aussitôt, comme à leur
    amorçage. L'effet pour OpenCode demande un redémarrage de chaque
    instance (il lit sa config au démarrage).
    """
    from common.sources import family_sources
    from instance.envfile import read_env_file
    from module_config.model import effective_active, generate, load_modules

    env_files = sorted(ENV_DIR.glob("*.env")) if ENV_DIR.is_dir() else []
    if not env_files:
        return
    modules = load_modules(family_sources("modules"))
    count = 0
    for env_file in env_files:
        values = read_env_file(env_file)
        config_dir = Path(values.get("OPENCODE_HOME", "")) / ".config" / "opencode"
        if not (config_dir / "AGENTS.md").is_file():
            continue
        generate(config_dir, modules, effective_active(config_dir, modules))
        count += 1
    if count:
        success(f"Configuration résolue pour {count} instance(s) existante(s).")
        info(f"Redémarrez-les pour appliquer : {PROG} restart <projet>")
