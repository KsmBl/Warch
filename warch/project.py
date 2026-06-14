"""Project model: manifest, package lists, layout scaffolding, git, build/shell."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from . import buildscript

MANIFEST = "warch.json"

DEFAULTS = {
    "name": "",
    "description": "",
    "distro": "arch",          # base distribution (see DISTROS)
    "arch": "x86_64",
    "profile": "releng",      # base archiso profile under /usr/share/archiso/configs
    "default_shell": "",       # e.g. /usr/bin/fish ; empty = leave the profile default
    "environment": "none",     # selected desktop/WM (see DESKTOPS)
    "qemu_memory": "4G",       # -m value
    "qemu_cpus": 4,            # -smp value
    "qemu_scale": 1.0,         # GTK display scale for the QEMU window (1.0 = native)
}

# Supported base distributions. "backend" selects the build flow in buildscript;
# "pkgtool"/"pkglabel" drive the package search + Packages-page labels; "aur" marks
# whether the AUR package list applies (Arch only).
DISTROS: dict[str, dict] = {
    "arch": {
        "label": "Arch Linux",
        "backend": "archiso",
        "pkglabel": "Official packages",
        "pkghint": "Installed from the Arch repos via pacman.",
        "aur": True,
        "suite": "",
    },
    "debian": {
        "label": "Debian 12 (Bookworm)",
        "backend": "live-build",
        "pkglabel": "APT packages",
        "pkghint": "Installed from the Debian archive via apt.",
        "aur": False,
        "suite": "bookworm",
    },
    "debian13": {
        "label": "Debian 13 (Trixie)",
        "backend": "live-build",
        "pkglabel": "APT packages",
        "pkghint": "Installed from the Debian archive via apt.",
        "aur": False,
        "suite": "trixie",
    },
}

DISTRO_ORDER = ["arch", "debian", "debian13"]

# Selectable desktops / window managers. "session" decides how the live image
# starts the environment:
#   xinit   -> autostart `startx` on tty1, .xinitrc execs the WM (X11 WMs)
#   wayland -> autostart the compositor on tty1 (Wayland WMs)
#   dm      -> enable a display manager + boot to graphical.target
#   None    -> plain TTY, nothing autostarts
# "packages" is keyed by distro family ("arch" or "deb") because the same
# environment has different package names on Arch vs Debian.
DESKTOPS: dict[str, dict] = {
    "none": {
        "label": "None (TTY only)",
        "packages": {"arch": [], "deb": []},
        "session": None,
        "launch": "boots to a text console",
    },
    "i3": {
        "label": "i3wm",
        "packages": {
            "arch": ["i3-wm", "i3status", "i3lock", "dmenu", "xterm",
                     "xorg-server", "xorg-xinit"],
            "deb": ["i3", "i3status", "i3lock", "dmenu", "xterm",
                    "xserver-xorg", "xinit"],
        },
        "session": "xinit",
        "exec": "i3",
        "launch": "X11 tiling WM, auto-started via startx on tty1",
    },
    "sway": {
        "label": "Sway",
        "packages": {
            "arch": ["sway", "swaybg", "swayidle", "swaylock", "foot", "wofi"],
            "deb": ["sway", "swaybg", "swayidle", "swaylock", "foot", "wofi"],
        },
        "session": "wayland",
        "exec": "sway",
        "launch": "Wayland tiling WM, auto-started on tty1",
    },
    "xfce4": {
        "label": "Xfce4",
        "packages": {
            "arch": ["xfce4", "xfce4-goodies", "xorg-server", "lightdm",
                     "lightdm-gtk-greeter"],
            "deb": ["xfce4", "xfce4-goodies", "xserver-xorg", "lightdm",
                    "lightdm-gtk-greeter"],
        },
        "session": "dm",
        "dm": "lightdm",
        "dm_session": "xfce",
        "launch": "Xfce desktop via the LightDM display manager",
    },
    "plasma": {
        "label": "KDE Plasma",
        "packages": {
            "arch": ["plasma-meta", "konsole", "sddm"],
            "deb": ["kde-plasma-desktop", "konsole", "sddm"],
        },
        "session": "dm",
        "dm": "sddm",
        "dm_session": "plasma.desktop",
        "launch": "KDE Plasma desktop via the SDDM display manager",
    },
    "gnome": {
        "label": "GNOME",
        "packages": {
            "arch": ["gnome", "gdm"],
            "deb": ["gnome-core", "gdm3"],
        },
        "session": "dm",
        "dm": "gdm",
        "dm_session": "",
        "launch": "GNOME desktop via the GDM display manager",
    },
}

DESKTOP_ORDER = ["i3", "sway", "xfce4", "plasma", "gnome", "none"]


def _distro_family(distro: str) -> str:
    """Map a distro to a package-naming family: Arch vs Debian."""
    return "arch" if distro == "arch" else "deb"


def desktop_packages(key: str, distro: str) -> list[str]:
    """Packages for a desktop on a given distro (correct names per family)."""
    return list(DESKTOPS[key]["packages"].get(_distro_family(distro), []))


# Union of every environment's packages (all families) — what we strip on switch.
_DESKTOP_PACKAGES = {
    p for d in DESKTOPS.values() for lst in d["packages"].values() for p in lst
}

# Live user provisioned for display-manager sessions. Display managers hide
# root, so an Arch/releng image (root-only) shows an empty greeter and can't be
# logged into. A boot-time oneshot creates "liveuser" with passwordless sudo;
# the per-DM autologin config below then logs it straight in.
LIVE_USER = "liveuser"

_LIVEUSER_SERVICE = (
    "[Unit]\n"
    "Description=Create the Warch live user (liveuser)\n"
    "Before=display-manager.service getty@tty1.service systemd-user-sessions.service\n"
    "ConditionPathExists=!/var/lib/warch-liveuser.done\n"
    "\n"
    "[Service]\n"
    "Type=oneshot\n"
    "RemainAfterExit=yes\n"
    "ExecStart=/usr/bin/bash -c '"
    # wheel (Arch) and sudo (Debian) may not both exist; create them so useradd
    # never fails. Passwordless sudo is granted via the drop-in below regardless.
    "groupadd -rf wheel; groupadd -rf sudo; groupadd -rf autologin; "
    f"id {LIVE_USER} &>/dev/null || useradd -m -G wheel,sudo,autologin -s /bin/bash {LIVE_USER}; "
    f"usermod -aG wheel,sudo,autologin {LIVE_USER}; passwd -d {LIVE_USER}; "
    "install -d -m 0750 /etc/sudoers.d; "
    f'echo \"{LIVE_USER} ALL=(ALL:ALL) NOPASSWD: ALL\" > /etc/sudoers.d/10-warch-liveuser; '
    "chmod 0440 /etc/sudoers.d/10-warch-liveuser; "
    "touch /var/lib/warch-liveuser.done'\n"
    "\n"
    "[Install]\n"
    "WantedBy=multi-user.target\n"
)

# airootfs files the Desktop feature owns. Text files carry this marker so we
# only ever overwrite/remove our own; symlinks are removed unconditionally.
_DESKTOP_MARKER = "# managed-by: warch-desktop"
_DESKTOP_TEXT = [
    "etc/skel/.config/fish/conf.d/10-warch-session.fish",
    "etc/skel/.zprofile",
    "etc/skel/.bash_profile",
    "etc/skel/.xinitrc",
    "etc/systemd/system/warch-liveuser.service",
    "etc/systemd/system/getty@tty1.service.d/autologin.conf",
    "etc/sddm.conf.d/autologin.conf",
    "etc/gdm/custom.conf",
    "etc/gdm3/daemon.conf",
    "etc/lightdm/lightdm.conf.d/20-warch-autologin.conf",
]
_DESKTOP_LINKS = [
    "etc/systemd/system/display-manager.service",
    "etc/systemd/system/default.target",
    "etc/systemd/system/multi-user.target.wants/warch-liveuser.service",
]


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
            "# Official-repo packages (one per line) — managed by Warch",
        )

    def set_aur_packages(self, items) -> None:
        self._write_list(
            self.packages_aur, items,
            "# AUR base-names (one per line) — built into a local repo by build.sh",
        )

    # ---- distro ---------------------------------------------------------
    def current_distro(self) -> str:
        key = self.manifest.get("distro", "arch")
        return key if key in DISTROS else "arch"

    def uses_aur(self) -> bool:
        return DISTROS[self.current_distro()]["aur"]

    # ---- desktop / window manager --------------------------------------
    def current_desktop(self) -> str:
        key = self.manifest.get("environment", "none")
        return key if key in DESKTOPS else "none"

    def _clear_desktop_files(self) -> None:
        """Remove every session file this feature owns (marker-guarded text,
        plus our symlinks), leaving the overlay clean to re-wire."""
        for rel in _DESKTOP_TEXT:
            p = self.airootfs / rel
            if p.is_file() and _DESKTOP_MARKER in p.read_text():
                p.unlink()
        for rel in _DESKTOP_LINKS:
            p = self.airootfs / rel
            if p.is_symlink() or p.exists():
                p.unlink()

    def _write_session(self, key: str) -> None:
        d = DESKTOPS[key]
        session = d["session"]
        distro = self.current_distro()
        is_arch = distro == "arch"

        def write_text(rel: str, body: str) -> None:
            p = self.airootfs / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(_DESKTOP_MARKER + "\n" + body)

        def link(rel: str, target: str) -> None:
            p = self.airootfs / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.symlink_to(target)

        def provision_liveuser() -> None:
            # Boot-time oneshot that creates liveuser with passwordless sudo.
            write_text("etc/systemd/system/warch-liveuser.service",
                       _LIVEUSER_SERVICE)
            link("etc/systemd/system/multi-user.target.wants/warch-liveuser.service",
                 "/etc/systemd/system/warch-liveuser.service")

        if session in ("xinit", "wayland"):
            launcher = "startx" if session == "xinit" else d["exec"]
            wayland = session == "wayland"

            # POSIX-sh login profile — covers zsh (the archiso releng default)
            # AND bash, so the session starts regardless of the chosen shell.
            sh_guard = '[ -z "$DISPLAY" ]'
            if wayland:
                sh_guard += ' && [ -z "$WAYLAND_DISPLAY" ]'
            sh_guard += ' && [ "$(tty)" = /dev/tty1 ]'
            # Only exec the launcher if it is actually installed — otherwise a
            # missing compositor/WM leaves the user staring at a black screen.
            miss = (f"warch: '{launcher}' is not installed in this image; "
                    "staying in a shell.")
            sh_body = (
                "# Auto-start the graphical session on the live console (tty1).\n"
                f"if {sh_guard}; then\n"
                f"    if command -v {launcher} >/dev/null 2>&1; then\n"
                f"        exec {launcher}\n"
                "    else\n"
                f'        echo "{miss}" >&2\n'
                "    fi\n"
                "fi\n"
            )
            write_text("etc/skel/.zprofile", sh_body)
            write_text("etc/skel/.bash_profile", sh_body)

            # fish equivalent (fish doesn't read the sh profiles above).
            fish_guard = 'status is-login; and test -z "$DISPLAY"'
            if wayland:
                fish_guard += '; and test -z "$WAYLAND_DISPLAY"'
            fish_guard += '; and test (tty) = /dev/tty1'
            write_text(
                "etc/skel/.config/fish/conf.d/10-warch-session.fish",
                "# Auto-start the graphical session on the live console (tty1).\n"
                f"if {fish_guard}\n"
                f"    if type -q {launcher}\n"
                f"        exec {launcher}\n"
                "    else\n"
                f'        echo "{miss}" >&2\n'
                "    end\n"
                "end\n",
            )

            if session == "xinit":
                write_text("etc/skel/.xinitrc", f"exec {d['exec']}\n")

            # Run the session as liveuser, not root: create the user and switch
            # tty1's autologin to it. useradd -m seeds its home from /etc/skel,
            # so the autostart profile above runs startx / the compositor.
            provision_liveuser()
            # agetty lives in /usr/bin on Arch, /sbin on Debian.
            agetty = "/usr/bin/agetty" if is_arch else "/sbin/agetty"
            write_text(
                "etc/systemd/system/getty@tty1.service.d/autologin.conf",
                "[Service]\n"
                "ExecStart=\n"
                f"ExecStart=-{agetty} --noreset --noclear "
                f"--autologin {LIVE_USER} - ${{TERM}}\n",
            )
        elif session == "dm":
            dm = d["dm"]
            # On Arch we enable the DM by symlinking its unit; on Debian
            # the DM package auto-enables display-manager.service on install
            # (and its unit name differs, e.g. gdm3), so we only set the target.
            if is_arch:
                link("etc/systemd/system/display-manager.service",
                     f"/usr/lib/systemd/system/{dm}.service")
            link("etc/systemd/system/default.target",
                 "/usr/lib/systemd/system/graphical.target")

            # Provision a real user (DMs hide root) and enable the oneshot.
            provision_liveuser()

            # Autologin liveuser through this DM so the desktop just starts.
            sess = d.get("dm_session", "")
            if dm == "sddm":
                body = f"[Autologin]\nUser={LIVE_USER}\n"
                if sess:
                    body += f"Session={sess}\n"
                write_text("etc/sddm.conf.d/autologin.conf", body)
            elif dm == "gdm":
                # Arch: /etc/gdm/custom.conf ; Debian: /etc/gdm3/daemon.conf
                gdm_conf = "etc/gdm/custom.conf" if is_arch else "etc/gdm3/daemon.conf"
                write_text(
                    gdm_conf,
                    "[daemon]\n"
                    "AutomaticLoginEnable=True\n"
                    f"AutomaticLogin={LIVE_USER}\n",
                )
            elif dm == "lightdm":
                body = f"[Seat:*]\nautologin-user={LIVE_USER}\n"
                if sess:
                    body += f"autologin-session={sess}\n"
                write_text("etc/lightdm/lightdm.conf.d/20-warch-autologin.conf",
                           body)
        # session is None -> nothing to write

    def set_desktop(self, key: str) -> str:
        """Switch the environment: swap its packages and rewrite session files.
        Other (user-added) packages are preserved. Returns a summary string."""
        if key not in DESKTOPS:
            raise ValueError(f"unknown desktop: {key!r}")
        d = DESKTOPS[key]
        pkgs = desktop_packages(key, self.current_distro())

        kept = [p for p in self.official_packages() if p not in _DESKTOP_PACKAGES]
        self.set_official_packages(kept + pkgs)

        self._clear_desktop_files()
        self._write_session(key)

        self.manifest["environment"] = key
        self.save()

        listed = ", ".join(pkgs) if pkgs else "no extra packages"
        return f"{d['label']} selected.\n\nPackages: {listed}\nStartup: {d['launch']}."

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
            self.git("commit", "-m", "Initial commit (Warch)", check=False)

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

    def qemu_binary(self) -> str:
        return {
            "x86_64": "qemu-system-x86_64",
            "i686": "qemu-system-i386",
            "aarch64": "qemu-system-aarch64",
        }.get(self.manifest.get("arch", "x86_64"), "qemu-system-x86_64")

    def qemu_command(self, iso: Path) -> list[str]:
        """Boot an ISO in QEMU (uses KVM acceleration when available).

        Mirrors:
            qemu-system-x86_64 -enable-kvm -m 4G -smp 4 -vga virtio \\
                -display gtk,gl=on -cdrom <iso>
        with the memory / CPU count taken from the project settings.
        """
        memory = str(self.manifest.get("qemu_memory", "4G")).strip() or "4G"
        cpus = int(self.manifest.get("qemu_cpus", 4) or 4)

        argv = [self.qemu_binary()]
        if os.path.exists("/dev/kvm"):
            argv += ["-enable-kvm"]
        argv += ["-m", memory, "-smp", str(cpus), "-vga", "virtio"]

        display = "gtk,gl=on"
        if self._qemu_scale() != 1.0:
            # let the guest framebuffer scale to fill the (scaled) window
            display += ",zoom-to-fit=on"
        argv += ["-display", display, "-cdrom", str(iso)]
        return argv

    def _qemu_scale(self) -> float:
        try:
            return max(1.0, float(self.manifest.get("qemu_scale", 1.0) or 1.0))
        except (TypeError, ValueError):
            return 1.0

    def qemu_env(self) -> dict[str, str]:
        """Environment overrides for the QEMU window scale (applied on launch).

        GTK scales whole-window by integer GDK_SCALE; any fractional part is
        applied to text via GDK_DPI_SCALE. Scale 1.0 changes nothing.
        """
        scale = self._qemu_scale()
        if scale == 1.0:
            return {}
        integer = max(1, round(scale))
        env = {"GDK_SCALE": str(integer)}
        frac = scale / integer
        if abs(frac - 1.0) > 0.01:
            env["GDK_DPI_SCALE"] = f"{frac:.3f}"
        return env

    # ---- factories ------------------------------------------------------
    @classmethod
    def create(cls, workspace: Path, name: str, description: str = "",
               default_shell: str = "", distro: str = "arch") -> "Project":
        if distro not in DISTROS:
            distro = "arch"
        p = cls(Path(workspace) / name)
        # archiso's base profile only makes sense for Arch; clear it otherwise.
        profile = "releng" if distro == "arch" else ""
        p.manifest.update(name=name, description=description,
                          default_shell=default_shell, distro=distro, profile=profile)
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
