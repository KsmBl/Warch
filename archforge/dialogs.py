"""Small async dialog helpers built on Adw.MessageDialog."""
from __future__ import annotations

from collections.abc import Callable

from gi.repository import Adw, Gtk


def prompt(parent: Gtk.Widget, heading: str, placeholder: str,
           on_ok: Callable[[str], None], text: str = "", body: str | None = None) -> None:
    dlg = Adw.MessageDialog.new(_window(parent), heading, body)
    entry = Gtk.Entry()
    entry.set_placeholder_text(placeholder)
    entry.set_text(text)
    entry.set_activates_default(True)
    dlg.set_extra_child(entry)
    dlg.add_response("cancel", "Cancel")
    dlg.add_response("ok", "OK")
    dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
    dlg.set_default_response("ok")
    dlg.set_close_response("cancel")

    def _resp(d, response):
        if response == "ok":
            value = entry.get_text().strip()
            if value:
                on_ok(value)
        d.destroy()

    dlg.connect("response", _resp)
    dlg.present()


def confirm(parent: Gtk.Widget, heading: str, body: str,
            on_yes: Callable[[], None], destructive: bool = True) -> None:
    dlg = Adw.MessageDialog.new(_window(parent), heading, body)
    dlg.add_response("cancel", "Cancel")
    dlg.add_response("ok", "Continue")
    appearance = (Adw.ResponseAppearance.DESTRUCTIVE if destructive
                  else Adw.ResponseAppearance.SUGGESTED)
    dlg.set_response_appearance("ok", appearance)
    dlg.set_default_response("cancel")
    dlg.set_close_response("cancel")

    def _resp(d, response):
        if response == "ok":
            on_yes()
        d.destroy()

    dlg.connect("response", _resp)
    dlg.present()


def info(parent: Gtk.Widget, heading: str, body: str) -> None:
    dlg = Adw.MessageDialog.new(_window(parent), heading, body)
    dlg.add_response("ok", "OK")
    dlg.set_default_response("ok")
    dlg.connect("response", lambda d, r: d.destroy())
    dlg.present()


def _window(widget: Gtk.Widget) -> Gtk.Window | None:
    root = widget.get_root()
    return root if isinstance(root, Gtk.Window) else None
