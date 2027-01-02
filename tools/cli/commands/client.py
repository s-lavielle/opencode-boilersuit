"""Commande `client` : le client graphique (OpenCode Desktop).

Sous-commandes :
  client status [<projet>]
  client install [--manuel]

Sert la procédure normalisée d'installation du client
(docs/utilisateur/installation-client.md) : plateforme, version de
référence, téléchargement du build adapté, puis installation sur l'hôte.

Pourquoi l'installation passe par un relais : la CLI tourne dans
l'image d'outillage — elle voit le dépôt, l'architecture du noyau et
les serveurs d'instances, mais ni les paquets de l'hôte ni ses
privilèges. L'alias déclaré `boilersuit.client.install`
(host-runner/commands/client-install.yaml) exécute la chaîne
dpkg/apt sur l'hôte via le démon relais, `pkexec` ouvrant la fenêtre de
mot de passe : l'installation reste une action consentie par l'humain.
À défaut (relais absent, pkexec annulé), le repli manuel s'affiche.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

from common.console import info, success, warn
from common.errors import CommandError
from common.paths import HOST_RUNNER_SRC_DIR, PROG, REPO_ROOT
from instance.aliases import resolve_project
from instance.envfile import write_env

# Catalogue d'alias et canal de relais du host-runner (source unique de
# l'argv d'installation : le YAML déclaré, jamais recopié ici).
if str(HOST_RUNNER_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(HOST_RUNNER_SRC_DIR))

import hostrelay  # noqa: E402
import sources  # noqa: E402
from hostrun import HostRunError, build_argv  # noqa: E402

USAGE = f"{PROG} client status [<projet>]\n       {PROG} client install [--manuel]"

INSTALL_ALIAS = "boilersuit.client.install"

# Build Desktop publié par l'updater OpenCode — « latest » uniquement :
# les builds Desktop ne sont pas épinglés par version. La version qui
# compte est celle du serveur, épinglée par le dépôt (voir
# reference_version) : un Desktop récent parle à tous les serveurs de la
# série.
DESKTOP_URL = "https://opencode.ai/update/api/latest/desktop/opencode/opencode-desktop-{target}.deb"

DOCKERFILE_VERSION_RE = re.compile(r"^ARG OPENCODE_VERSION=(\S+)", re.MULTILINE)


def _target(machine: str | None = None) -> str:
    """Cible de build Desktop déduite de l'architecture du noyau.

    Le noyau est celui de l'hôte : la valeur est juste même depuis
    l'image d'outillage.
    """
    machine = machine or os.uname().machine
    if machine in ("x86_64", "amd64"):
        return "linux-amd64"
    if machine in ("aarch64", "arm64"):
        return "linux-arm64"
    raise CommandError(f"Architecture non prise en charge : {machine}")


def reference_version(dockerfile: Path) -> str:
    """Version d'OpenCode épinglée par le dépôt (ARG OPENCODE_VERSION)."""
    if not dockerfile.is_file():
        return ""
    match = DOCKERFILE_VERSION_RE.search(dockerfile.read_text(encoding="utf-8"))
    return match.group(1) if match else ""


def _download(url: str, dest: Path) -> int:
    """Télécharge `url` vers `dest` — retourne la taille écrite."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url, timeout=60) as response, dest.open("wb") as out:
            shutil.copyfileobj(response, out)
    except OSError as exc:
        raise CommandError(f"Téléchargement impossible : {exc}") from exc
    return dest.stat().st_size


def _server_version(port: int, password: str) -> tuple[str, str]:
    """(version du serveur d'instance, détail d'erreur) — GET /api/info."""
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/info")
    if password:
        token = base64.b64encode(f"opencode:{password}".encode()).decode()
        request.add_header("Authorization", f"Basic {token}")
    try:
        with urllib.request.urlopen(request, timeout=2.0) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError) as exc:
        return "", str(exc)
    return str(data.get("version", "")), ""


def install_alias():
    """Alias d'installation du socle — sa présence dit que le relais sait installer."""
    alias = sources.load_socle().get(INSTALL_ALIAS)
    if alias is None:
        raise CommandError(f"alias {INSTALL_ALIAS} absent du catalogue du socle")
    return alias


def install_argv(alias, deb: Path) -> list[str]:
    """Argv de l'alias d'installation, expandé depuis sa déclaration YAML."""
    try:
        return build_argv(alias, {"chemin": str(deb)})
    except HostRunError as exc:
        raise CommandError(str(exc)) from exc


def _host_install(deb: Path) -> tuple[bool, str]:
    """Exécute l'installation sur l'hôte via le démon relais."""
    alias = install_alias()
    return hostrelay.request(install_argv(alias, deb), timeout=alias.timeout)


def _print_host_checks() -> None:
    """Contrôle du client installé — commandes à lancer sur l'hôte."""
    print("Client installé — à contrôler sur l'hôte :")
    print("  dpkg -l | grep -i opencode     # paquet .deb")
    print("  ls /opt/OpenCode               # l'application elle-même")


def _print_reference(target: str, reference: str) -> None:
    print(f"  plateforme : {target}")
    print(f"  référence  : {reference or '?'} (OPENCODE_VERSION du Dockerfile)")
    print(f"  build      : {DESKTOP_URL.format(target=target)}")


def _manual_procedure(url: str, filename: str, project_dir: Path | None) -> None:
    """Repli manuel — à lancer sur l'hôte, quand le relais n'a pas pu."""
    print("Procédure manuelle — à lancer sur l'hôte :")
    print(f"  curl -fL -o tmp/{filename} {url}")
    print("  dpkg -l | grep -i opencode                 # un ancien client ?")
    print("  sudo apt remove --purge <ancien-paquet>    # si oui")
    print(f"  sudo apt install ./tmp/{filename}")


def _status(project_dir: Path | None) -> int:
    target = _target()
    reference = reference_version(REPO_ROOT / "Dockerfile")

    print()
    print("Client graphique (OpenCode Desktop)")
    _print_reference(target, reference)
    print()
    _print_host_checks()

    if project_dir is None:
        return 0

    inst = write_env(project_dir)
    version, detail = _server_version(inst.port, inst.password)
    print()
    if not version:
        warn(f"Serveur de l'instance injoignable ({detail})")
        info(f"  démarrez l'instance : {PROG} start {project_dir}")
        return 0
    line = f"Serveur de l'instance : {version} (http://127.0.0.1:{inst.port})"
    if reference and version != reference:
        warn(f"{line} — en écart avec la référence {reference}")
    else:
        success(f"{line} — en phase avec la référence")
    return 0


def _install(project_dir: Path | None, *, manual: bool) -> int:
    target = _target()
    reference = reference_version(REPO_ROOT / "Dockerfile")
    url = DESKTOP_URL.format(target=target)
    filename = url.rsplit("/", 1)[-1]
    dest = REPO_ROOT / "tmp" / filename

    print()
    print("Installation du client graphique (OpenCode Desktop)")
    _print_reference(target, reference)
    if reference:
        print("  (le client Desktop se distribue en « latest » : c'est le")
        print("   serveur qui porte la version de référence)")

    if manual:
        print()
        _manual_procedure(url, filename, project_dir)
        return 0

    info(f"Téléchargement de {filename} ...")
    size = _download(url, dest)
    success(f"Téléchargé : tmp/{filename} ({size // (1024 * 1024)} Mo)")

    print()
    info("Installation sur l'hôte — une fenêtre de mot de passe système va")
    info("s'ouvrir (pkexec) : retrait de l'ancien client, puis installation.")
    ok, detail = _host_install(dest)
    print()
    if not ok:
        warn("Installation automatique impossible.")
        for line in detail.splitlines():
            info(f"  {line}")
        print()
        _manual_procedure(url, filename, project_dir)
        return 1

    success("Client installé sur l'hôte.")
    if detail.strip():
        print(detail)
    suffix = f" {project_dir}" if project_dir else ""
    print(f"Vérification : {PROG} client status{suffix}")
    return 0


def cmd_client(args: list[str]) -> int:
    """`boilersuit client status [<projet>]` / `client install [--manuel]`."""
    flags: dict = {}
    pos: list[str] = []
    for arg in args:
        if arg == "--manuel":
            flags["manual"] = True
        elif arg.startswith("-"):
            raise CommandError(f"Option inconnue : {arg}")
        else:
            pos.append(arg)
    if not pos or pos[0] not in ("status", "install") or len(pos) > 2:
        raise CommandError(f"Usage : {USAGE}")

    project_dir = resolve_project(pos[1]) if len(pos) == 2 else None
    if pos[0] == "status":
        return _status(project_dir)
    return _install(project_dir, manual=flags.get("manual", False))
