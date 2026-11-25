"""Identité d'une instance OpenCode.

Un projet est identifié par son chemin absolu : `basename` + `sha256[:6]`
du chemin. Le même triplet dérive le fichier `.env.d/<nom>-<hash>.env`,
le HOME `opencode-home/<nom>-<hash>` et le nom de projet Compose
`opencode-<nom>-<hash>`. Deux projets homonymes ne peuvent donc pas
entrer en collision.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from common.paths import ENV_DIR, HOME_BASE, SERVICE_PORT_OFFSET


def project_hash(project_dir: Path) -> str:
    """Hash court et stable du chemin absolu (équivalent `sha256sum | cut -c1-6`)."""
    return hashlib.sha256(str(project_dir).encode("utf-8")).hexdigest()[:6]


@dataclass(frozen=True)
class Instance:
    """État dérivé d'un projet, équivalent des globales bash de write_env."""

    project_dir: Path
    name: str
    hash6: str
    port: int
    password: str = ""

    @property
    def instance_id(self) -> str:
        return f"{self.name}-{self.hash6}"

    @property
    def env_file(self) -> Path:
        return ENV_DIR / f"{self.instance_id}.env"

    @property
    def home(self) -> Path:
        return HOME_BASE / self.instance_id

    @property
    def compose_project(self) -> str:
        return f"opencode-{self.instance_id}"

    @property
    def config_dir(self) -> Path:
        return self.home / ".config" / "opencode"

    @property
    def runner_socket(self) -> Path:
        return self.home / "project-runner.sock"

    @property
    def runner_pid_file(self) -> Path:
        return self.home / "project-runner.pid"

    @property
    def host_runner_socket(self) -> Path:
        return self.home / "host-runner.sock"

    @property
    def host_runner_pid_file(self) -> Path:
        return self.home / "host-runner.pid"

    @property
    def service_port(self) -> int:
        """Port du service managé OpenCode v2 (OPENCODE_PORT + 10000)."""
        return self.port + SERVICE_PORT_OFFSET

    @property
    def settings_file(self) -> Path:
        return self.config_dir / "project-settings.yaml"

    @property
    def settings_status_file(self) -> Path:
        return self.config_dir / "project-settings.status"


def make_instance(project_dir: Path, port: int, password: str = "") -> Instance:
    project_dir = Path(project_dir).resolve()
    return Instance(
        project_dir=project_dir,
        name=project_dir.name,
        hash6=project_hash(project_dir),
        port=port,
        password=password,
    )
