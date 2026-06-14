"""Small async dialog helpers built on plain GTK4.

Uses Gtk.AlertDialog for message/confirm dialogs and a modal Gtk.Window for the
input dialogs (which need entry/dropdown children). No libadwaita, so dialogs
get the system theme and normal window decorations.
"""
from __future__ import annotations

from collections.abc import Callable

from gi.repository import Gtk


def _window(widget: Gtk.Widget) -> Gtk.Window | None:
    root = widget.get_root()
    return root if isinstance(root, Gtk.Window) else None


def info(parent: Gtk.Widget, heading: str, body: str) -> None:
    dlg = Gtk.AlertDialog()
    dlg.set_modal(True)
    dlg.set_message(heading)
    if body:
        dlg.set_detail(body)
    dlg.set_buttons(["OK"])
    dlg.show(_window(parent))


def confirm(parent: Gtk.Widget, heading: str, body: str,
            on_yes: Callable[[], None], destructive: bool = True) -> None:
    dlg = Gtk.AlertDialog()
    dlg.set_modal(True)
    dlg.set_message(heading)
    if body:
        dlg.set_detail(body)
    dlg.set_buttons(["Cancel", "Continue"])
    dlg.set_cancel_button(0)
    dlg.set_default_button(1)

    def _done(d, result):
        try:
            idx = d.choose_finish(result)
        except Exception:
            return
        if idx == 1:
            on_yes()

    dlg.choose(_window(parent), None, _done)


def _modal(parent: Gtk.Widget, title: str) -> tuple[Gtk.Window, Gtk.Box]:
    win = Gtk.Window()
    win.set_title(title)
    win.set_modal(True)
    win.set_transient_for(_window(parent))
    win.set_default_size(440, -1)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    for side in ("top", "bottom", "start", "end"):
        getattr(box, f"set_margin_{side}")(16)
    win.set_child(box)

    # Esc closes the dialog.
    esc = Gtk.EventControllerKey()
    esc.connect("key-pressed", lambda _c, kv, *_: win.close() if kv == 0xff1b else False)
    win.add_controller(esc)
    return win, box


def _actions(win: Gtk.Window, ok_label: str, accept: Callable[[], bool]) -> Gtk.Box:
    """Cancel/OK row. `accept` returns True when the input is valid (-> close)."""
    cancel = Gtk.Button(label="Cancel")
    cancel.connect("clicked", lambda *_: win.close())
    ok = Gtk.Button(label=ok_label)
    ok.add_css_class("suggested-action")

    def _ok(*_):
        if accept():
            win.close()

    ok.connect("clicked", _ok)
    win._default_ok = ok  # exposed so callers can wire Entry "activate"
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    row.set_halign(Gtk.Align.END)
    row.append(cancel)
    row.append(ok)
    return row


def prompt(parent: Gtk.Widget, heading: str, placeholder: str,
           on_ok: Callable[[str], None], text: str = "", body: str | None = None) -> None:
    win, box = _modal(parent, heading)
    if body:
        box.append(Gtk.Label(label=body, xalign=0, wrap=True))
    entry = Gtk.Entry()
    entry.set_placeholder_text(placeholder)
    entry.set_text(text)
    box.append(entry)

    def accept() -> bool:
        value = entry.get_text().strip()
        if value:
            on_ok(value)
            return True
        return False

    box.append(_actions(win, "OK", accept))
    entry.connect("activate", lambda *_: win._default_ok.emit("clicked"))
    win.present()
    entry.grab_focus()


def new_project(parent: Gtk.Widget, body: str, choices: list[tuple[str, str]],
                on_ok: Callable[[str, str], None]) -> None:
    """Ask for a project name + base distribution. choices = [(key, label), …].
    Calls on_ok(name, distro_key)."""
    win, box = _modal(parent, "New project")
    if body:
        box.append(Gtk.Label(label=body, xalign=0, wrap=True))

    name = Gtk.Entry()
    name.set_placeholder_text("e.g. benchmark-iso")
    box.append(name)

    distro_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    distro_row.append(Gtk.Label(label="Distribution"))
    dropdown = Gtk.DropDown.new_from_strings([label for _, label in choices])
    dropdown.set_hexpand(True)
    distro_row.append(dropdown)
    box.append(distro_row)

    def accept() -> bool:
        value = name.get_text().strip()
        if value:
            on_ok(value, choices[dropdown.get_selected()][0])
            return True
        return False

    box.append(_actions(win, "Create", accept))
    name.connect("activate", lambda *_: win._default_ok.emit("clicked"))
    win.present()
    name.grab_focus()
