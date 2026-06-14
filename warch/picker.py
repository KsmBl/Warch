"""Startup project picker: choose, create, or import an ISO project."""
from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

from gi.repository import Gtk

from . import config, dialogs
from .project import DISTRO_ORDER, DISTROS, Project


class ProjectPicker(Gtk.ApplicationWindow):
    def __init__(self, app, on_open: Callable[[Project], None]):
        super().__init__(application=app)
        self.on_open = on_open
        self.set_title("Warch — Projects")
        self.set_default_size(560, 560)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        # Top toolbar: New / Import.
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for side in ("top", "bottom", "start", "end"):
            getattr(bar, f"set_margin_{side}")(8)
        new_btn = Gtk.Button(label="New")
        new_btn.add_css_class("suggested-action")
        new_btn.connect("clicked", self._new)
        import_btn = Gtk.Button(label="Import…")
        import_btn.connect("clicked", self._import)
        bar.append(new_btn)
        spacer = Gtk.Label(hexpand=True)
        bar.append(spacer)
        bar.append(import_btn)
        outer.append(bar)
        outer.append(Gtk.Separator())

        heading = Gtk.Label(xalign=0)
        heading.set_markup("<b>Select a project</b>")
        for side in ("top", "start", "end"):
            getattr(heading, f"set_margin_{side}")(12)
        outer.append(heading)
        sub = Gtk.Label(
            label="Each project is its own git-tracked ISO configuration.",
            xalign=0, wrap=True)
        sub.add_css_class("dim-label")
        for side in ("start", "end", "bottom"):
            getattr(sub, f"set_margin_{side}")(12)
        outer.append(sub)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.listbox.add_css_class("rich-list")
        self.listbox.connect("row-activated", self._on_row_activated)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_child(self.listbox)
        scroller.set_vexpand(True)
        outer.append(scroller)

        self.set_child(outer)
        self._reload()

    def _reload(self) -> None:
        while (row := self.listbox.get_first_child()) is not None:
            self.listbox.remove(row)

        paths = config.project_paths()
        if not paths:
            row = Gtk.ListBoxRow()
            row.set_activatable(False)
            box = self._row_text(
                "No projects yet",
                "Use “New” to create one, or “Import…” to add an existing folder.")
            box.set_margin_top(8)
            box.set_margin_bottom(8)
            box.set_margin_start(8)
            row.set_child(box)
            self.listbox.append(row)
            return

        for path in paths:
            try:
                project = Project(path)
            except OSError:
                continue
            self.listbox.append(self._project_row(project, path))

    def _project_row(self, project: Project, path: Path) -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow()
        row._project = project  # picked up by _on_row_activated
        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for side in ("top", "bottom", "start", "end"):
            getattr(hbox, f"set_margin_{side}")(8)

        text = self._row_text(
            project.name,
            project.manifest.get("description", "") or str(path))
        text.set_hexpand(True)
        hbox.append(text)

        delete = Gtk.Button.new_from_icon_name("user-trash-symbolic")
        delete.set_tooltip_text("Delete project (removes the folder from disk)")
        delete.set_valign(Gtk.Align.CENTER)
        delete.add_css_class("flat")
        delete.connect("clicked", lambda _b, p=path: self._delete(p))
        hbox.append(delete)

        arrow = Gtk.Image.new_from_icon_name("go-next-symbolic")
        arrow.set_valign(Gtk.Align.CENTER)
        hbox.append(arrow)

        row.set_child(hbox)
        return row

    @staticmethod
    def _row_text(title: str, subtitle: str) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        t = Gtk.Label(label=title, xalign=0)
        t.add_css_class("heading")
        box.append(t)
        s = Gtk.Label(label=subtitle, xalign=0, wrap=True)
        s.add_css_class("dim-label")
        box.append(s)
        return box

    def _on_row_activated(self, _listbox, row) -> None:
        project = getattr(row, "_project", None)
        if project is not None:
            self.on_open(project)

    def _delete(self, path: Path) -> None:
        def do() -> None:
            try:
                shutil.rmtree(path)
            except OSError as e:
                dialogs.info(self, "Delete failed", str(e))
                return
            config.unregister(path)
            self._reload()

        dialogs.confirm(
            self, "Delete project?",
            f"Permanently delete “{path.name}” and its entire folder?\n{path}\n\n"
            "This cannot be undone.",
            do,
        )

    def _new(self, *_):
        def do(name: str, distro: str):
            name = name.strip().replace(" ", "-")
            target = config.workspace() / name
            if (target / "warch.json").exists():
                dialogs.info(self, "Already exists",
                             f"A project named “{name}” already exists.")
                config.register(target)
                self._reload()
                return
            project = Project.create(config.workspace(), name, distro=distro)
            config.register(project.path)
            self.on_open(project)

        dialogs.new_project(
            self, f"Created in {config.workspace()}",
            [(k, DISTROS[k]["label"]) for k in DISTRO_ORDER], do)

    def _import(self, *_):
        dialog = Gtk.FileDialog()
        dialog.set_title("Import project folder")
        dialog.select_folder(self, None, self._import_done)

    def _import_done(self, dialog, result) -> None:
        try:
            folder = dialog.select_folder_finish(result)
        except Exception:
            return
        if folder is None:
            return
        path = Path(folder.get_path())
        project = Project.import_existing(path)
        config.register(project.path)
        self.on_open(project)
