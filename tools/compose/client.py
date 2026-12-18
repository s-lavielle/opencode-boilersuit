"""Frontière Docker : le SEUL module qui parle à `docker compose`.

Même convention que le bash : le compose de base est passé explicitement
en `-f` (dès qu'un `-f` est fourni, Compose ignore le `./compose.yaml`
implicite), puis les fragments Compose des modules actifs.
"""

from __future__ import annotations

import codecs
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from common.paths import MODULES_DIR, OUTILLAGE_DOCKERFILE, OUTILLAGE_IMAGE, REPO_ROOT, SERVICE
from instance.identity import Instance

BASE_COMPOSE_FILE = REPO_ROOT / "compose.yaml"

# ---------------------------------------------------------------------------
# Artefact : binaire OpenCode patché (Dockerfile.opencode)
# ---------------------------------------------------------------------------
# Le binaire de l'image du projet vient de l'image artefact
# `opencode-patched:<version>` (construite à part par `Dockerfile.opencode` :
# sources d'opencode + patch de l'UI web, voir INSTALL-dev « Version
# d'OpenCode Server »). La version est le défaut `ARG OPENCODE_VERSION` du
# Dockerfile du projet — source unique, consommée par sa ligne `FROM`.


def opencode_artifact_name() -> str | None:
    """Nom de l'image artefact du binaire OpenCode, lu dans le Dockerfile."""
    match = re.search(r"^ARG OPENCODE_VERSION=(\S+)", (REPO_ROOT / "Dockerfile").read_text(), re.MULTILINE)
    return f"opencode-patched:{match.group(1)}" if match else None


def missing_opencode_artifact() -> str | None:
    """L'image artefact du binaire, si absente du daemon local ; sinon None.

    Garde-fou de `boilersuit build` : sans cette image, le build du projet
    échouerait sur un `FROM` introuvable — message docker peu explicite.
    """
    name = opencode_artifact_name()
    if not name:
        return None
    if subprocess.run(["docker", "image", "inspect", name], capture_output=True).returncode == 0:
        return None
    return name


def module_catalog() -> dict:
    """Catalogue modules du dépôt (toutes sources). Jamais bloquant."""
    from common.sources import family_sources
    from module_config import load_modules

    return load_modules(family_sources("modules"))


def active_module_names(instance: Instance) -> list[str]:
    """Modules actifs de l'instance (manifeste, sinon inférés du opencode.jsonc)."""
    try:
        from module_config import effective_active

        return list(effective_active(instance.config_dir, module_catalog()))
    except Exception:  # noqa: BLE001 — jamais bloquant pour docker
        return []


def module_compose_files(instance: Instance) -> list[Path]:
    """Fragments Compose (`modules/<auteur>/<bibliotheque>/compose.yaml`) des modules actifs."""
    try:
        modules = module_catalog()
    except Exception:  # noqa: BLE001 — jamais bloquant pour docker
        modules = {}
    files: list[Path] = []
    for name in active_module_names(instance):
        mod = modules.get(name)
        fragment = mod.compose_file if mod else MODULES_DIR / name / "compose.yaml"
        if fragment and fragment.is_file():
            files.append(fragment)
    return files


@dataclass
class Compose:
    """Invocation de `docker compose` pour une instance."""

    env_file: Path
    project_name: str
    files: list[Path] = field(default_factory=lambda: [BASE_COMPOSE_FILE])

    def cmd(self, *args: str) -> list[str]:
        command = ["docker", "compose", "--env-file", str(self.env_file), "-p", self.project_name]
        for f in self.files:
            command += ["-f", str(f)]
        command += list(args)
        return command

    def run(self, *args: str, **kwargs) -> subprocess.CompletedProcess:
        kwargs.setdefault("check", False)
        command = self.cmd(*args)
        try:
            return subprocess.run(command, **kwargs)
        except OSError as exc:
            # Docker absent/erreur de lancement : équivalent du message
            # "command not found" du bash (code 127, jamais une exception).
            return subprocess.CompletedProcess(command, 127, stdout="", stderr=str(exc))

    # --- état ---

    def ps_services(self, status: str | None = None) -> list[str]:
        args = ["ps"]
        if status:
            args += ["--status", status]
        args.append("--services")
        result = self.run(*args, capture_output=True, text=True)
        if result.returncode != 0:
            return []
        return [line for line in result.stdout.splitlines() if line]

    def service_running(self) -> bool:
        return SERVICE in self.ps_services(status="running")

    def service_exists(self) -> bool:
        return SERVICE in self.ps_services(status="all") or SERVICE in self.ps_services()

    # --- cycle de vie ---

    def up(self) -> subprocess.CompletedProcess:
        # Tous les services du projet (opencode + sidecars de modules) :
        # un sidecar déclaré par un fragment doit démarrer avec l'instance.
        return self.run("up", "-d")

    def stop_all(self) -> subprocess.CompletedProcess:
        # Idem à l'arrêt : un sidecar ne doit jamais survivre au stop —
        # il garderait son port d'instance occupé.
        return self.run("stop")

    def down(self) -> subprocess.CompletedProcess:
        return self.run("down")

    def build(self, modules_arg: str) -> subprocess.CompletedProcess:
        return self.run("build", "--build-arg", f"MODULES={modules_arg}", SERVICE)

    def logs_tail(self, tail: int = 50) -> subprocess.CompletedProcess:
        return self.run("logs", f"--tail={tail}", SERVICE, capture_output=True, text=True)

    # --- exécution dans le conteneur ---

    def exec_service(self, *args: str, tty: bool = False, **kwargs) -> subprocess.CompletedProcess:
        """`compose exec [-T] <service> ...` — tty=True pour l'interaction utilisateur."""
        prefix = ["exec"] if tty else ["exec", "-T"]
        return self.run(*prefix, SERVICE, *args, **kwargs)

    def exec_opencode(self, *args: str, tty: bool = False, **kwargs) -> subprocess.CompletedProcess:
        """`compose exec [-T] <service> opencode ...` (la CLI OpenCode dans le conteneur)."""
        return self.exec_service("opencode", *args, tty=tty, **kwargs)

    def exec_opencode_stream(self, *args: str, tty: bool = False) -> tuple[int, str]:
        """`compose exec [-T] <service> opencode ...` en streamant la sortie.

        La sortie est affichée au fil de l'eau tout en étant capturée, pour
        pouvoir la relire ensuite (ex. extraction du lien de `opencode pair`).
        stdin reste hérité : les prompts interactifs restent utilisables.
        Retourne (code de retour, sortie complète).
        """
        prefix = ["exec"] if tty else ["exec", "-T"]
        command = self.cmd(*prefix, SERVICE, "opencode", *args)
        try:
            proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except OSError as exc:
            # Docker absent/erreur de lancement : équivalent de run() (code 127).
            return 127, str(exc)
        # Décodage incrémental : un chunk peut couper un caractère UTF-8.
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        captured: list[str] = []
        assert proc.stdout is not None
        while True:
            chunk = proc.stdout.read1(65536)
            if not chunk:
                break
            text = decoder.decode(chunk)
            captured.append(text)
            sys.stdout.write(text)
            sys.stdout.flush()
        captured.append(decoder.decode(b"", True))
        return proc.wait(), "".join(captured)


def compose_for(instance: Instance) -> Compose:
    """Client Compose de l'instance (compose de base + fragments des modules actifs)."""
    return Compose(
        env_file=instance.env_file,
        project_name=instance.compose_project,
        files=[BASE_COMPOSE_FILE, *module_compose_files(instance)],
    )


def build_outillage() -> subprocess.CompletedProcess:
    """Construit l'image d'outillage (`Dockerfile.outillage`), hors stack Compose.

    Image d'exécution du mode container : le code reste monté depuis le
    checkout, l'image ne porte que l'interpréteur et les dépendances.
    """
    command = [
        "docker", "build",
        "-f", str(OUTILLAGE_DOCKERFILE),
        "-t", OUTILLAGE_IMAGE,
        str(REPO_ROOT),
    ]
    try:
        return subprocess.run(command, check=False)
    except OSError as exc:
        # Docker absent : équivalent du "command not found" du bash.
        return subprocess.CompletedProcess(command, 127, stdout="", stderr=str(exc))


@dataclass
class ContainerIdentity:
    """Ce que le conteneur en marche sert réellement (port, HOME monté)."""

    port: str = ""
    home: str = ""


def container_identity(compose: Compose) -> ContainerIdentity | None:
    """Identité du conteneur en marche, None s'il n'y en a pas.

    Un conteneur créé depuis un AUTRE checkout du template partage le nom
    Compose mais pas l'état : le comparer à l'instance courante évite de
    confondre deux installations.
    """
    result = compose.run("ps", "-q", SERVICE, capture_output=True, text=True)
    lines = (result.stdout or "").strip().splitlines()
    if not lines:
        return None
    cid = lines[0]

    ident = ContainerIdentity()

    cmd = subprocess.run(
        ["docker", "inspect", "--format", "{{range .Config.Cmd}}{{println .}}{{end}}", cid],
        capture_output=True, text=True, check=False,
    )
    cmd_lines = (cmd.stdout or "").splitlines()
    if "--port" in cmd_lines:
        idx = cmd_lines.index("--port")
        if idx + 1 < len(cmd_lines):
            ident.port = cmd_lines[idx + 1]

    mounts = subprocess.run(
        ["docker", "inspect", "--format",
         r'{{range .Mounts}}{{printf "%s|%s\n" .Source .Destination}}{{end}}', cid],
        capture_output=True, text=True, check=False,
    )
    for line in (mounts.stdout or "").splitlines():
        src, sep, dst = line.partition("|")
        if sep and dst == "/tmp/opencode-home":
            ident.home = src

    return ident
