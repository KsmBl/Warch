"""Packages page: edit the official-repo and AUR package sets."""
from __future__ import annotations

from collections.abc import Callable

from gi.repository import Gtk


class _ListEditor(Gtk.Box):
    def __init__(self, title: str, subtitle: str, items: list[str],
                 on_change: Callable[[list[str]], None]):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.on_change = on_change
        self.set_hexpand(True)
        for m in ("top", "bottom", "start", "end"):
            getattr(self, f"set_margin_{m}")(12)

        heading = Gtk.Label(label=title, xalign=0)
        heading.add_css_class("title-4")
        sub = Gtk.Label(label=subtitle, xalign=0)
        sub.add_css_class("dim-label")
        sub.set_wrap(True)
        self.append(heading)
        self.append(sub)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.MULTIPLE)
        self.listbox.add_css_class("boxed-list")
        scroller = Gtk.ScrolledWindow()
        scroller.set_child(self.listbox)
        scroller.set_vexpand(True)
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.append(scroller)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.entry = Gtk.Entry()
        self.entry.set_hexpand(True)
        self.entry.set_placeholder_text("package name…")
        self.entry.connect("activate", self._add)
        add_btn = Gtk.Button(label="Add")
        add_btn.add_css_class("suggested-action")
        add_btn.connect("clicked", self._add)
        rm_btn = Gtk.Button(label="Remove")
        rm_btn.add_css_class("destructive-action")
        rm_btn.connect("clicked", self._remove)
        row.append(self.entry)
        row.append(add_btn)
        row.append(rm_btn)
        self.append(row)

        for it in items:
            self._append_row(it)

    def _append_row(self, text: str) -> None:
        row = Gtk.ListBoxRow()
        label = Gtk.Label(label=text, xalign=0)
        label.set_margin_top(8)
        label.set_margin_bottom(8)
        label.set_margin_start(10)
        label.set_margin_end(10)
        row.set_child(label)
        row.pkg_name = text  # type: ignore[attr-defined]
        self.listbox.append(row)

    def items(self) -> list[str]:
        out = []
        child = self.listbox.get_first_child()
        while child is not None:
            out.append(child.pkg_name)
            child = child.get_next_sibling()
        return out

    def _add(self, *_):
        text = self.entry.get_text().strip()
        self.entry.set_text("")
        if text and text not in self.items():
            self._append_row(text)
            self.on_change(self.items())

    def _remove(self, *_):
        for row in list(self.listbox.get_selected_rows()):
            self.listbox.remove(row)
        self.on_change(self.items())


class PackagesPage(Gtk.Box):
    def __init__(self, project):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.project = project

        official = _ListEditor(
            "Official packages",
            "Installed from the Arch repos via pacman.",
            project.official_packages(),
            project.set_official_packages,
        )
        aur = _ListEditor(
            "AUR packages",
            "Base-names from the AUR. Built locally and injected at build time "
            "(e.g. yay-bin).",
            project.aur_packages(),
            project.set_aur_packages,
        )
        official.set_hexpand(True)
        aur.set_hexpand(True)
        self.append(official)
        self.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
        self.append(aur)
