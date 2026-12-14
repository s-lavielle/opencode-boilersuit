"""Récupération des plugins cœur depuis leur dépôt source (GitHub…).

Deux états d'un même répertoire `plugins/<nom>/` — jamais deux chemins :

- **vendorisé** (état normal) : copie plate du dépôt source, sans `.git` —
  ce que le dépôt boilersuit embarque, plus `PROVENANCE.md` (propre à
  boilersuit) ;
- **version de travail** (`--dev`) : clone git réel du dépôt source, à
  même `plugins/<nom>/` — on y développe, on commit et on pousse avec git
  classique, sans jamais reconfigurer le chemin du plugin.

`pull` remplace l'état courant par la version demandée. Il refuse de
détruire du travail :

- modifications non commitées dans la version de travail ;
- commits non poussés dans la version de travail (le remplacement les
  perdrait) ;
- modifications non commitées de la copie vendorisée côté boilersuit
  (hors PROVENANCE.md).

Pourquoi un clone même en mode normal (plutôt qu'un tarball) : git sait
tout faire — résoudre une branche, un tag ou un SHA, et servir de source
locale en test — sans identité ni clé pour un dépôt public.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from common.console import error, info, success
from common.errors import CommandError
from common.paths import PLUGINS_DIR

PROVENANCE = "PROVENANCE.md"
SOURCE_RE = re.compile(r"^- \*\*Source\*\*\s*:\s*`?([^`\s]+)`?", re.MULTILINE)
COMMIT_RE = re.compile(r"^- \*\*Commit repris\*\*\s*:.*$", re.MULTILINE)


@dataclass
class Provenance:
    url: str
    note: str  # note humaine du « Commit repris » (peut être vide)


def git(*args: str, cwd: Path | None = None) -> str:
    """Exécute git et renvoie sa sortie ; CommandError en cas d'échec."""
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise CommandError(f"git {' '.join(args)} : {proc.stderr.strip() or 'échec'}")
    return proc.stdout.strip()


def read_provenance(plugin_dir: Path) -> Provenance:
    """Lit la source déclarée ; refuse si elle manque ou est illisible."""
    path = plugin_dir / PROVENANCE
    if not path.is_file():
        raise CommandError(
            f"{path} introuvable : la source du plugin n'est pas déclarée."
        )
    text = path.read_text()
    match = SOURCE_RE.search(text)
    if not match:
        raise CommandError(
            f"{path} : pas de ligne « - **Source** : <url> » — source indéterminée."
        )
    note = ""
    commit_line = COMMIT_RE.search(text)
    if commit_line and "—" in commit_line.group(0):
        note = commit_line.group(0).split("—", 1)[1].strip()
    return Provenance(url=match.group(1), note=note)


def write_provenance(plugin_dir: Path, url: str, sha: str, when: str) -> None:
    """Écrit ou met à jour PROVENANCE.md (seul fichier propre à boilersuit).

    Seule la ligne « Commit repris » bouge (sha + date) : le reste du
    fichier — note humaine, politique de synchro — est laissé en place.
    Une note qui décrivait l'ancien commit est retirée (elle serait
    fausse) et signalée.
    """
    path = plugin_dir / PROVENANCE
    line = f"- **Commit repris** : `{sha}` ({when})"
    if path.is_file():
        text = path.read_text()
        old = COMMIT_RE.search(text)
        if old and "—" in old.group(0):
            info("Note du « Commit repris » retirée (elle décrivait l'ancien commit).")
        text = SOURCE_RE.sub(f"- **Source** : `{url}`", text, count=1) if SOURCE_RE.search(text) else text
        text = COMMIT_RE.sub(line, text, count=1) if old else text + f"\n{line}\n"
        path.write_text(text)
        return
    path.write_text(
        "# Provenance\n\n"
        f"Copie vendorisée du plugin autonome [`{url}`]({url}).\n\n"
        f"- **Source** : `{url}`\n"
        f"{line}\n"
        "- **Licence** : MIT\n"
    )


def is_dev(plugin_dir: Path) -> bool:
    return (plugin_dir / ".git").exists()


def dev_state(plugin_dir: Path) -> tuple[bool, int]:
    """État de la version de travail : (modifications non commitées, commits non poussés).

    « Non poussé » = commit de HEAD atteignable depuis aucune ref
    distante — indépendant de la déclaration d'un amont local.
    """
    dirty = bool(git("status", "--porcelain", cwd=plugin_dir))
    ahead = int(git("rev-list", "--count", "HEAD", "--not", "--remotes", cwd=plugin_dir) or "0")
    return dirty, ahead


def vendored_edits(plugin_dir: Path) -> bool:
    """Modifications non commitées de la copie vendorisée côté boilersuit.

    PROVENANCE.md est exclu : il bouge à chaque reprise, c'est le jeu.
    Hors dépôt git (test), pas de contrôle.
    """
    try:
        toplevel = git("rev-parse", "--show-toplevel", cwd=plugin_dir)
    except CommandError:
        return False
    out = git("status", "--porcelain", "--", str(plugin_dir), cwd=Path(toplevel))
    for line in out.splitlines():
        path = line[3:].strip().strip('"')
        if path.endswith(PROVENANCE):
            continue
        return True
    return False


def clone_source(url: str, ref: str | None, dest: Path) -> str:
    """Clone la source dans dest (vide) et y place le ref ; renvoie le SHA."""
    dest.mkdir(parents=True)
    git("clone", "--quiet", url, str(dest))
    if ref:
        git("checkout", "--quiet", ref, cwd=dest)
    return git("rev-parse", "HEAD", cwd=dest)


def commit_date(dest: Path) -> str:
    return git("log", "-1", "--format=%cs", cwd=dest) or date.today().isoformat()


def replace_dir(src: Path, dest: Path, keep: Path | None = None) -> None:
    """Remplace dest par src, en préservant le fichier keep (PROVENANCE.md)."""
    saved: Path | None = None
    if keep is not None and keep.exists():
        saved = Path(tempfile.mkdtemp()) / keep.name
        shutil.copy2(keep, saved)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.move(str(src), str(dest))
    if saved is not None:
        shutil.copy2(saved, keep)


def pull(
    name: str,
    ref: str | None = None,
    dev: bool = False,
    plugins_dir: Path | None = None,
) -> None:
    """Bascule plugins/<nom> vers la version de travail (--dev) ou vendorisée."""
    base = PLUGINS_DIR if plugins_dir is None else plugins_dir
    plugin_dir = base / name
    if not plugin_dir.is_dir():
        raise CommandError(f"Plugin inconnu : {name} (pas de {plugin_dir}).")
    prov = read_provenance(plugin_dir)

    if is_dev(plugin_dir):
        dirty, ahead = dev_state(plugin_dir)
        if dirty:
            raise CommandError(
                f"{plugin_dir} : modifications non commitées dans la version de "
                "travail — committez (et poussez) avant de continuer."
            )
        if ahead:
            raise CommandError(
                f"{plugin_dir} : {ahead} commit(s) non poussé(s) dans la version de "
                "travail — poussez-les avant de continuer, ils seraient perdus."
            )
        if dev:
            info(f"{name} : déjà en version de travail, propre — réinstallation.")
    elif vendored_edits(plugin_dir):
        raise CommandError(
            f"{plugin_dir} : modifications non commitées de la copie vendorisée "
            "(hors PROVENANCE.md) — committez ou restaurez avant de continuer."
        )

    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / name
        sha = clone_source(prov.url, ref, clone)
        when = commit_date(clone)

        if dev:
            # Version de travail : le clone devient plugins/<nom>, .git
            # compris. PROVENANCE.md est préservé et exclu localement du
            # clone : il reste propre à boilersuit sans salir son statut.
            provenance_text = (plugin_dir / PROVENANCE).read_text()
            replace_dir(clone, plugin_dir)
            (plugin_dir / PROVENANCE).write_text(provenance_text)
            exclude = plugin_dir / ".git" / "info" / "exclude"
            exclude.parent.mkdir(parents=True, exist_ok=True)
            if PROVENANCE not in exclude.read_text().splitlines():
                exclude.write_text(exclude.read_text() + f"\n{PROVENANCE}\n")
            success(f"{name} : version de travail installée dans {plugin_dir} ({sha[:12]}).")
            info("Travaillez, committez et poussez avec git ; "
                 f"`{name}` se revendorise ensuite avec un `plugin pull` simple.")
            return

        # Version vendorisée : sans .git, PROVENANCE.md régénéré à part.
        replace_dir(clone, plugin_dir, keep=plugin_dir / PROVENANCE)
        shutil.rmtree(plugin_dir / ".git", ignore_errors=True)
        write_provenance(plugin_dir, prov.url, sha, when)
        success(f"{name} : copie vendorisée mise à jour ({sha[:12]} du {when}).")
