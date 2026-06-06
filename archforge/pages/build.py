"""Build page: run build.sh in a terminal (so sudo can prompt) and find the ISO."""
from __future__ import annotations

import subprocess

from gi.repository import Gtk

from .. import dialogs
from ..terminal import TerminalView


class BuildPage(Gtk.Box):
    def __init__(self, project):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.project = project

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bar.set_margin_top(8)
        bar.set_margin_bottom(8)
        bar.set_margin_start(8)
        bar.set_margin_end(8)

        build_btn = Gtk.Button(label="Build ISO")
        build_btn.add_css_class("suggested-action")
        build_btn.set_tooltip_text("Run build.sh (mkarchiso) — prompts for sudo in the terminal")
        build_btn.connect("clicked", self._build)

        self.open_btn = Gtk.Button(label="Open output folder")
        self.open_btn.connect("clicked", self._open_out)

        self.iso_label = Gtk.Label(xalign=0)
        self.iso_label.set_hexpand(True)
        self.iso_label.add_css_class("dim-label")
        self.iso_label.set_ellipsize(3)  # END

        bar.append(build_btn)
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

    def _build(self, *_):
        ok = self.terminal.run(self.project.build_command(), cwd=str(self.project.path))
        if not ok:
            dialogs.info(
                self, "No terminal available",
                "Could not start the build: no embedded VTE and no external "
                "terminal found. Install 'vte4', or run ./build.sh manually.",
            )

    def _open_out(self, *_):
        self.project.out.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.Popen(["xdg-open", str(self.project.out)])
        except OSError as e:
            dialogs.info(self, "Could not open", str(e))
