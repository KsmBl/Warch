"""Build page: run build.sh in a terminal (so sudo can prompt), find the ISO,
and boot it in QEMU."""
from __future__ import annotations

import os
import shutil
import subprocess
import time

from gi.repository import GLib, Gtk

from .. import buildscript, dialogs
from ..terminal import TerminalView


class BuildPage(Gtk.Box):
    def __init__(self, project):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.project = project
        self._watch_id = 0
        self._build_started = 0.0

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for m in ("top", "bottom", "start", "end"):
            getattr(bar, f"set_margin_{m}")(8)

        build_btn = Gtk.Button(label="Build ISO")
        build_btn.add_css_class("suggested-action")
        build_btn.set_tooltip_text("Run build.sh — prompts for sudo in the terminal")
        build_btn.connect("clicked", self._build)

        self.qemu_btn = Gtk.Button(label="Run in QEMU")
        self.qemu_btn.set_tooltip_text("Boot the last built ISO in a QEMU VM")
        self.qemu_btn.connect("clicked", self._run_qemu)

        refresh_btn = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        refresh_btn.set_tooltip_text("Re-scan the output folder for ISOs")
        refresh_btn.connect("clicked", lambda *_: self.refresh())

        self.open_btn = Gtk.Button(label="Open output folder")
        self.open_btn.connect("clicked", self._open_out)

        self.iso_label = Gtk.Label(xalign=0)
        self.iso_label.set_hexpand(True)
        self.iso_label.add_css_class("dim-label")
        self.iso_label.set_ellipsize(3)  # END

        bar.append(build_btn)
        bar.append(self.qemu_btn)
        bar.append(refresh_btn)
        bar.append(self.open_btn)
        bar.append(self.iso_label)
        self.append(bar)
        self.append(Gtk.Separator())

        self.terminal = TerminalView()
        self.terminal.set_vexpand(True)
        self.append(self.terminal)

        self.refresh()

    def refresh(self) -> None:
        iso = self.project.last_iso()
        if iso:
            size_mb = iso.stat().st_size / (1024 * 1024)
            self.iso_label.set_text(f"Last ISO: {iso.name} ({size_mb:.0f} MiB)")
        else:
            self.iso_label.set_text("No ISO built yet.")
        self.qemu_btn.set_sensitive(iso is not None)

    def _build(self, *_):
        # Always regenerate build.sh from the manifest first, so changes to the
        # build template (or the project's distro/packages) can't leave a stale
        # script behind. The script is auto-generated and not meant to be edited.
        buildscript.write(self.project)
        self._build_started = time.time()
        ok = self.terminal.run(
            self.project.build_command(),
            cwd=str(self.project.path),
            on_exit=self.refresh,
        )
        if not ok:
            dialogs.info(
                self, "No terminal available",
                "Could not start the build: no embedded VTE and no external "
                "terminal found. Install 'vte4', or run ./build.sh manually.",
            )
            return
        # The build runs asynchronously; poll the output folder so a finished
        # ISO appears without having to leave and re-enter the tab. (on_exit
        # covers the embedded terminal; this also covers the external one.)
        self._start_watch()

    def _start_watch(self) -> None:
        if self._watch_id:
            return
        self._watch_id = GLib.timeout_add_seconds(3, self._tick)

    def _tick(self) -> bool:
        self.refresh()
        iso = self.project.last_iso()
        # Stop once a freshly built ISO has shown up.
        if iso and iso.stat().st_mtime >= self._build_started - 1:
            self._watch_id = 0
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    def _run_qemu(self, *_):
        iso = self.project.last_iso()
        if not iso:
            dialogs.info(self, "No ISO", "Build an ISO first.")
            return
        binary = self.project.qemu_binary()
        if not shutil.which(binary):
            dialogs.info(
                self, "QEMU not found",
                f"“{binary}” is not installed. Install QEMU, e.g.\n\n"
                "sudo pacman -S qemu-desktop",
            )
            return
        try:
            env = {**os.environ, **self.project.qemu_env()}
            subprocess.Popen(self.project.qemu_command(iso), env=env)
        except OSError as e:
            dialogs.info(self, "Could not start QEMU", str(e))

    def _open_out(self, *_):
        self.project.out.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.Popen(["xdg-open", str(self.project.out)])
        except OSError as e:
            dialogs.info(self, "Could not open", str(e))
