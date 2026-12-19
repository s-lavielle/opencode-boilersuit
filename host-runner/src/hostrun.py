"""Construction d'argv et exécution sans shell (host-runner).

Principe : l'agent ne fournit que des valeurs de paramètres. Les valeurs
sont validées (enum / regexp ancrée) puis reconduites telles quelles —
chaque valeur devient un seul élément d'argv, `subprocess.run` sans
shell : aucune interprétation de métacaractères n'est possible.

Chaque exécution est journalisée (alias, paramètres, code de sortie) sur
stderr, qui atterrit dans le journal de l'instance (`host-runner.log`).
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

from catalog import PLACEHOLDER_RE, Alias, CatalogError, load_relay

MAX_OUTPUT = 100_000


class HostRunError(Exception):
    """Refus avant exécution, ou échec d'exécution à rapporter à l'agent."""


def build_argv(
    alias: Alias,
    values: Mapping[str, str],
    internal: Mapping[str, str] | None = None,
) -> list[str]:
    """Construit l'argv d'un alias à partir des paramètres nommés fournis.

    `values` vient de l'agent ; `internal` porte les paramètres réservés
    remplis par le serveur (`{project}`) — un nom réservé présent dans
    `values` est refusé, jamais recopié depuis l'agent.
    """
    provided: dict[str, str] = {}
    internal = internal or {}

    for key, value in values.items():
        param = alias.params.get(key)

        if param is None:
            raise HostRunError(f"paramètre inconnu pour {alias.name} : {key}")
        if param.internal:
            raise HostRunError(f"paramètre réservé (fourni par le serveur) : {key}")

        try:
            provided[key] = param.validate(str(value))
        except CatalogError as exc:
            raise HostRunError(str(exc)) from exc

    argv: list[str] = []

    for element in alias.argv:
        match = PLACEHOLDER_RE.fullmatch(element)

        if match is None:
            argv.append(element)
            continue

        param = alias.params[match.group(1)]

        if param.internal:
            if param.name not in internal:
                raise HostRunError(f"paramètre réservé manquant : {param.name}")
            value = internal[param.name]
        elif param.name in provided:
            value = provided[param.name]
        elif param.default is not None:
            value = param.default
        elif param.required:
            raise HostRunError(f"paramètre obligatoire manquant : {param.name}")
        else:
            continue

        if param.flag:
            argv.extend([param.flag, value])
        else:
            argv.append(value)

    return argv


def _audit(alias: Alias, values: Mapping[str, str], exit_code: int, duration: float) -> None:
    line = (
        f"host-run {datetime.now(timezone.utc).isoformat(timespec='seconds')} "
        f"alias={alias.name} exit={exit_code} duree={duration:.2f}s "
        f"params={json.dumps(dict(values), ensure_ascii=False, sort_keys=True)}"
    )
    print(line, file=sys.stderr, flush=True)


def run_alias(
    alias: Alias,
    values: Mapping[str, str],
    cwd: str | Path,
    internal: Mapping[str, str] | None = None,
) -> str:
    """Valide, exécute (sans shell) et rapporte la sortie d'un alias.

    Un alias `relay: <canal>` est routé vers son canal de relais
    (`host-runner/relays/<canal>.py`, ex. exécution sur l'hôte) plutôt
    qu'exécuté localement — la forme de argv a été validée au chargement.
    """
    argv = build_argv(alias, values, internal)
    started = time.monotonic()

    if alias.relay is not None:
        ok, detail = load_relay(alias.relay).request(argv, alias.timeout)
        _audit(alias, values, 0 if ok else 1, time.monotonic() - started)
        return detail if ok else f"Commande échouée :\n{detail}"

    try:
        result = subprocess.run(
            argv,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            check=False,
            timeout=alias.timeout,
        )
    except FileNotFoundError:
        _audit(alias, values, -1, time.monotonic() - started)
        raise HostRunError(f"binaire introuvable : {argv[0]}") from None
    except PermissionError:
        _audit(alias, values, -1, time.monotonic() - started)
        raise HostRunError(f"binaire non exécutable : {argv[0]}") from None
    except subprocess.TimeoutExpired:
        _audit(alias, values, -2, time.monotonic() - started)
        raise HostRunError(
            f"commande expirée après {alias.timeout}s : {alias.name}"
        ) from None

    duration = time.monotonic() - started
    _audit(alias, values, result.returncode, duration)

    output = (result.stdout or "") + (result.stderr or "")

    if len(output) > MAX_OUTPUT:
        output = output[:MAX_OUTPUT] + "\n[sortie tronquée]"

    if result.returncode != 0:
        return f"Commande échouée (code {result.returncode}) :\n{output}"

    return output or "(commande terminée sans sortie)"
