"""Desktop page: pick and install one desktop / window manager."""
from __future__ import annotations

from gi.repository import Gtk

from .. import widgets
from ..project import DESKTOP_ORDER, DESKTOPS, desktop_packages


class DesktopPage(Gtk.ScrolledWindow):
    def __init__(self, project):
        super().__init__()
        self.project = project
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{side}")(16)
        self.set_child(box)

        box.append(widgets.heading("Desktop / window manager"))
        box.append(widgets.hint(
            "Pick one environment to install — it applies immediately. Selecting "
            "one swaps that environment's packages and rewrites how the live ISO "
            "starts the session; your other packages are left untouched."))

        current = project.current_desktop()
        distro = project.current_distro()
        self._buttons: dict[str, Gtk.CheckButton] = {}
        leader: Gtk.CheckButton | None = None

        frame = Gtk.Frame()
        listbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        frame.set_child(listbox)
        box.append(frame)

        for i, key in enumerate(DESKTOP_ORDER):
            d = DESKTOPS[key]
            if i:
                listbox.append(Gtk.Separator())
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            for side in ("top", "bottom", "start", "end"):
                getattr(row, f"set_margin_{side}")(8)

            radio = Gtk.CheckButton()
            radio.set_valign(Gtk.Align.CENTER)
            if leader is None:
                leader = radio
            else:
                radio.set_group(leader)
            radio.set_active(key == current)
            self._buttons[key] = radio
            row.append(radio)
            # Connected after set_active above so the initial state doesn't apply.
            radio.connect("toggled", self._on_toggled, key)

            text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            title = Gtk.Label(label=d["label"], xalign=0)
            title.add_css_class("heading")
            text.append(title)
            desc = Gtk.Label(label=self._describe(d, desktop_packages(key, distro)),
                             xalign=0, wrap=True)
            desc.add_css_class("dim-label")
            text.append(desc)
            text.set_hexpand(True)
            row.append(text)

            # clicking the row text toggles its radio
            click = Gtk.GestureClick()
            click.connect("released", lambda *_a, r=radio: r.set_active(True))
            row.add_controller(click)

            listbox.append(row)

        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.add_css_class("dim-label")
        box.append(self.status)

    @staticmethod
    def _describe(d: dict, packages: list[str]) -> str:
        if packages:
            return f"{d['launch']}\n{', '.join(packages)}"
        return d["launch"]

    def _on_toggled(self, radio: Gtk.CheckButton, key: str) -> None:
        # A group change fires twice (old off, new on); only act on the new one.
        if not radio.get_active():
            return
        summary = self.project.set_desktop(key)
        self.status.set_text(summary)
