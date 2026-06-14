"""Plain-GTK4 form helpers.

Warch deliberately avoids libadwaita so it follows the system GTK theme (native
button styling, e.g. under Xfce) and uses normal server-side window decorations
instead of client-side header bars. These helpers cover the few "preferences"
patterns we used to get from Adw rows.
"""
from __future__ import annotations

from gi.repository import GLib, Gtk


def heading(text: str) -> Gtk.Label:
    """A bold, left-aligned section header."""
    lbl = Gtk.Label(xalign=0)
    lbl.set_markup(f"<b>{GLib.markup_escape_text(text)}</b>")
    lbl.set_margin_top(6)
    return lbl


def hint(text: str) -> Gtk.Label:
    """A dimmed, wrapping explanatory label."""
    lbl = Gtk.Label(xalign=0, label=text, wrap=True)
    lbl.add_css_class("dim-label")
    return lbl


def form_grid() -> Gtk.Grid:
    """A two-column (label / control) grid for a settings form."""
    grid = Gtk.Grid(column_spacing=12, row_spacing=8)
    grid.set_margin_start(6)
    grid.set_margin_end(6)
    return grid


def add_field(grid: Gtk.Grid, row: int, label: str, widget: Gtk.Widget) -> Gtk.Widget:
    """Attach a 'Label: [widget]' pair at the given grid row; returns widget."""
    lbl = Gtk.Label(label=label, xalign=0)
    lbl.set_valign(Gtk.Align.CENTER)
    grid.attach(lbl, 0, row, 1, 1)
    widget.set_hexpand(True)
    grid.attach(widget, 1, row, 1, 1)
    return widget


def button_row(*buttons: Gtk.Widget) -> Gtk.Box:
    """A right-aligned horizontal row of buttons."""
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    row.set_halign(Gtk.Align.END)
    row.set_margin_top(6)
    for b in buttons:
        row.append(b)
    return row


def page(content: Gtk.Widget, margin: int = 16) -> Gtk.ScrolledWindow:
    """Wrap page content in a vertically-scrolling, padded container."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    for side in ("top", "bottom", "start", "end"):
        getattr(box, f"set_margin_{side}")(margin)
    box.append(content)
    scroller = Gtk.ScrolledWindow()
    scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroller.set_child(box)
    scroller.set_vexpand(True)
    return scroller
