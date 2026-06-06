"""Project model: manifest, package lists, layout scaffolding, git, build/shell."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from . import buildscript

MANIFEST = "archforge.json"

DEFAULTS = {
    "name": "",
    "description": "",
    "arch": "x86_64",
    "profile": "releng",      # base archiso profile under /usr/share/archiso/configs
    "default_shell": "",       # e.g. /usr/bin/fish ; empty = leave the profile default
}


class Project:
    def __init__(self, path: str | Path):
        self.path = Path(path).resolve()
        self.manifest: dict = dict(DEFAULTS)
        self.load()

    # ---- manifest -------------------------------------------------------
    @property
    def manifest_file(self) -> Path:
        return self.path / MANIFEST

    def load(self) -> None:
        if self.manifest_file.exists():
            try:
                self.manifest.update(json.loads(self.manifest_file.read_text()))
            except (json.JSONDecodeError, OSError):
                pass
        if not self.manifest.get("name"):
            self.manifest["name"] = self.path.name

    def save(self) -> None:
        self.path.mkdir(parents=True, exist_ok=True)
        self.manifest_file.write_text(json.dumps(self.manifest, indent=2) + "\n")

    # ---- paths ----------------------------------------------------------
    @property
    def name(self) -> str:
        return self.manifest.get("name") or self.path.name

    @property
    def airootfs(self) -> Path:
        return self.path / "airootfs"

    @property
    def packages_extra(self) -> Path:
        return self.path / "packages.extra.txt"

    @property
    def packages_aur(self) -> Path:
        return self.path / "packages.aur.txt"

    @property
    def build_script(self) -> Path:
        return self.path / "build.sh"

    @property
    def work(self) -> Path:
        return self.path / "work"

    @property
    def out(self) -> Path:
        return self.path / "out"

    @property
    def chroot_root(self) -> Path:
        """The fully-populated rootfs produced by a build (for arch-chroot)."""
        return self.work / self.manifest.get("arch", "x86_64") / "airootfs"

    def last_iso(self) -> Path | None:
        if not self.out.exists():
            return None
        isos = sorted(self.out.glob("*.iso"), key=lambda p: p.stat().st_mtime, reverse=True)
        return isos[0] if isos else None

    def chroot_available(self) -> bool:
        return (self.chroot_root / "usr" / "bin" / "bash").exists()

    # ---- package lists --------------------------------------------------
    @staticmethod
    def _read_list(f: Path) -> list[str]:
        if not f.exists():
            return []
        items = []
        for line in f.read_text().splitlines():
            s = line.strip()
            if s and not s.startswith("#"):
                items.append(s)
        return items

    @staticmethod
    def _write_list(f: Path, items, header: str) -> None:
        uniq = sorted(dict.fromkeys(i.strip() for i in items if i.strip()))
        f.write_text(header + "\n\n" + "\n".join(uniq) + "\n")

    def official_packages(self) -> list[str]:
        return self._read_list(self.packages_extra)

    def aur_packages(self) -> list[str]:
        return self._read_list(self.packages_aur)

    def set_official_packages(self, items) -> None:
        self._write_list(
            self.packages_extra, items,
            "# Official-repo packages (one per line) — managed by ArchForge",
        )

    def set_aur_packages(self, items) -> None:
        self._write_list(
            self.packages_aur, items,
            "# AUR base-names (one per line) — built into a local repo by build.sh",
        )

    # ---- git ------------------------------------------------------------
    def git(self, *args, check=True) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "-C", str(self.path), *args],
            capture_output=True, text=True, check=check,
        )

    def is_git(self) -> bool:
        return (self.path / ".git").exists()

    def ensure_gitignore(self) -> None:
        gi = self.path / ".gitignore"
        wanted = ["/profile/", "/work/", "/out/", "/aur/"]
        existing = gi.read_text().splitlines() if gi.exists() else []
        changed = False
        for w in wanted:
            if w not in existing:
                existing.append(w)
                changed = True
        if changed or not gi.exists():
            gi.write_text("\n".join(existing).strip() + "\n")

    def git_init(self) -> None:
        if not self.is_git():
            self.git("init")
            self.ensure_gitignore()
            self.git("add", "-A", check=False)
            self.git("commit", "-m", "Initial commit (ArchForge)", check=False)

    def git_status(self) -> str:
        if not self.is_git():
            return ""
        return self.git("status", "--short", "--branch", check=False).stdout

    def git_log(self, n: int = 30) -> str:
        if not self.is_git():
            return ""
        return self.git("log", f"-n{n}", "--oneline", "--graph", "--decorate", check=False).stdout

    def git_branch(self) -> str:
        if not self.is_git():
            return "(not a git repo)"
        r = self.git("rev-parse", "--abbrev-ref", "HEAD", check=False)
        return r.stdout.strip() or "(no commits yet)"

    def git_commit_all(self, message: str) -> subprocess.CompletedProcess:
        self.git("add", "-A", check=False)
        return self.git("commit", "-m", message, check=False)

    # ---- layout ---------------------------------------------------------
    def ensure_layout(self, regenerate_build: bool = False) -> None:
        self.path.mkdir(parents=True, exist_ok=True)
        (self.airootfs / "etc").mkdir(parents=True, exist_ok=True)
        if not self.packages_extra.exists():
            self.set_official_packages([])
        if not self.packages_aur.exists():
            self.set_aur_packages([])
        if regenerate_build or not self.build_script.exists():
            buildscript.write(self)
        self.ensure_gitignore()
        if not self.manifest_file.exists():
            self.save()

    # ---- commands -------------------------------------------------------
    def build_command(self) -> list[str]:
        return ["bash", str(self.build_script)]

    def overlay_shell(self) -> tuple[list[str], str]:
        """A shell whose CWD is the airootfs overlay (edit the files you ship)."""
        shell = os.environ.get("SHELL", "/bin/bash")
        return [shell], str(self.airootfs)

    def chroot_command(self) -> list[str]:
        """True immersion into the built rootfs (needs a prior build + sudo)."""
        return ["sudo", "arch-chroot", str(self.chroot_root)]

    # ---- factories ------------------------------------------------------
    @classmethod
    def create(cls, workspace: Path, name: str, description: str = "",
               default_shell: str = "") -> "Project":
        p = cls(Path(workspace) / name)
        p.manifest.update(name=name, description=description, default_shell=default_shell)
        p.ensure_layout()
        p.save()
        p.git_init()
        return p

    @classmethod
    def import_existing(cls, path: str | Path, regenerate_build: bool = False) -> "Project":
        p = cls(path)
        p.ensure_layout(regenerate_build=regenerate_build)
        p.save()
        if not p.is_git():
            p.git_init()
        return p
