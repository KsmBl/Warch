"""Embedded VTE terminal with a graceful fallback to an external terminal.

VTE for GTK4 ships as `Vte-3.91` (Arch package `vte4`). If it is not installed
we fall back to spawning the user's external terminal emulator, so the shell /
chroot / build features keep working either way.
"""
from __future__ import annotations

import os
import shutil
import subprocess

import gi
from gi.repository import GLib, Gtk

HAVE_VTE = False
try:
    gi.require_version("Vte", "3.91")
    from gi.repository import Vte  # noqa: E402
    HAVE_VTE = True
except (ValueError, ImportError):
    Vte = None  # type: ignore

# name -> argv prefix that runs the rest as a command
_EXTERNALS = [
    ("foot", ["foot"]),
    ("alacritty", ["alacritty", "-e"]),
    ("kitty", ["kitty"]),
    ("wezterm", ["wezterm", "-e"]),
    ("xfce4-terminal", ["xfce4-terminal", "-x"]),
    ("gnome-terminal", ["gnome-terminal", "--"]),
    ("konsole", ["konsole", "-e"]),
    ("xterm", ["xterm", "-e"]),
]


def _external_prefix() -> list[str] | None:
    t = os.environ.get("TERMINAL")
    if t and shutil.which(t):
        return [t, "-e"]
    for name, prefix in _EXTERNALS:
        if shutil.which(name):
            return prefix
    return None


def launch_external(argv: list[str], cwd: str | None = None) -> bool:
    prefix = _external_prefix()
    if not prefix:
        return False
    try:
        subprocess.Popen(prefix + argv, cwd=cwd)
        return True
    except OSError:
        return False


class TerminalView(Gtk.Box):
    """A panel containing an embedded terminal, or a hint if VTE is missing."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.term = None
        self._exit_handler = 0
        if HAVE_VTE:
            self.term = Vte.Terminal()
            self.term.set_vexpand(True)
            self.term.set_hexpand(True)
            self.term.set_scrollback_lines(10000)
            scroller = Gtk.ScrolledWindow()
            scroller.set_child(self.term)
            scroller.set_vexpand(True)
            self.append(scroller)
        else:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            box.set_valign(Gtk.Align.CENTER)
            box.set_vexpand(True)
            icon = Gtk.Image.new_from_icon_name("utilities-terminal-symbolic")
            icon.set_pixel_size(48)
            lbl = Gtk.Label()
            lbl.set_wrap(True)
            lbl.set_justify(Gtk.Justification.CENTER)
            lbl.set_markup(
                "Embedded terminal needs the GTK4 VTE binding.\n"
                "Install it with:\n\n"
                "<tt>sudo pacman -S vte4</tt>\n\n"
                "Until then, shells open in an external terminal window."
            )
            box.append(icon)
            box.append(lbl)
            self.append(box)

    def run(self, argv: list[str], cwd: str | None = None,
            on_exit=None) -> bool:
        """Run argv in the embedded terminal, or externally as a fallback.

        on_exit (if given) fires when the embedded child exits. With an external
        terminal there is no exit signal, so it won't fire in that case.
        """
        if HAVE_VTE and self.term is not None:
            if self._exit_handler:
                self.term.disconnect(self._exit_handler)
                self._exit_handler = 0
            if on_exit is not None:
                self._exit_handler = self.term.connect(
                    "child-exited", lambda *_: on_exit())
            envv = [f"{k}={v}" for k, v in os.environ.items()]
            self.term.spawn_async(
                Vte.PtyFlags.DEFAULT,
                cwd,
                argv,
                envv,
                GLib.SpawnFlags.DEFAULT,
                None,   # child_setup
                None,   # child_setup_data
                -1,     # timeout
                None,   # cancellable
                None,   # callback
                None,   # user_data
            )
            self.term.grab_focus()
            return True
        return launch_external(argv, cwd=cwd)
