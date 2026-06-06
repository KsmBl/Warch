"""Shell page: drop into an immersion shell rooted in the project's airootfs.

Two modes:
  * Overlay shell — a shell whose CWD is airootfs/, to edit the files you ship.
  * Chroot shell  — sudo arch-chroot into the fully-populated rootfs from the
                    last build, for true immersion with every package present.
"""
from __future__ import annotations

from gi.repository import Gtk

from .. import dialogs
from ..terminal import TerminalView


class ShellPage(Gtk.Box):
    def __init__(self, project):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.project = project

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bar.set_margin_top(8)
        bar.set_margin_bottom(8)
        bar.set_margin_start(8)
        bar.set_margin_end(8)

        overlay_btn = Gtk.Button(label="Overlay shell")
        overlay_btn.set_tooltip_text("Shell rooted at airootfs/ — edit the files you ship")
        overlay_btn.connect("clicked", self._overlay)

        chroot_btn = Gtk.Button(label="Chroot (built rootfs)")
        chroot_btn.set_tooltip_text(
            "sudo arch-chroot into the last build's rootfs — needs a completed build")
        chroot_btn.add_css_class("suggested-action")
        chroot_btn.connect("clicked", self._chroot)

        self.hint = Gtk.Label(xalign=0)
        self.hint.set_hexpand(True)
        self.hint.add_css_class("dim-label")

        bar.append(overlay_btn)
        bar.append(chroot_btn)
        bar.append(self.hint)
        self.append(bar)
        self.append(Gtk.Separator())

        self.terminal = TerminalView()
        self.terminal.set_vexpand(True)
        self.append(self.terminal)

        self._update_hint()

    def _update_hint(self) -> None:
        if self.project.chroot_available():
            self.hint.set_text("Chroot rootfs ready (from last build).")
        else:
            self.hint.set_text("No built rootfs yet — run a build to enable chroot.")

    def _overlay(self, *_):
        argv, cwd = self.project.overlay_shell()
        self.terminal.run(argv, cwd=cwd)

    def _chroot(self, *_):
        self._update_hint()
        if not self.project.chroot_available():
            dialogs.info(
                self, "No rootfs to chroot into",
                "arch-chroot needs the fully-populated rootfs that mkarchiso "
                "builds. Run a build first (Build tab), then try again.\n\n"
                f"Expected at: {self.project.chroot_root}",
            )
            return

        def do():
            self.terminal.run(self.project.chroot_command(), cwd=str(self.project.path))

        dialogs.confirm(
            self, "Enter chroot?",
            "This runs 'sudo arch-chroot' into the built rootfs. You will be "
            "asked for your sudo password in the terminal. Changes here affect "
            "the build tree, not your airootfs overlay.",
            do, destructive=False,
        )
