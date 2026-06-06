"""Startup project picker: choose, create, or import an ISO project."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from gi.repository import Adw, Gio, Gtk

from . import config, dialogs
from .project import Project


class ProjectPicker(Adw.ApplicationWindow):
    def __init__(self, app, on_open: Callable[[Project], None]):
        super().__init__(application=app)
        self.on_open = on_open
        self.set_title("ArchForge — Projects")
        self.set_default_size(560, 560)

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()

        new_btn = Gtk.Button(label="New")
        new_btn.add_css_class("suggested-action")
        new_btn.connect("clicked", self._new)
        import_btn = Gtk.Button(label="Import…")
        import_btn.connect("clicked", self._import)
        header.pack_start(new_btn)
        header.pack_end(import_btn)
        toolbar.add_top_bar(header)

        self.page = Adw.PreferencesPage()
        self.group = Adw.PreferencesGroup(
            title="Select a project",
            description="Each project is its own git-tracked ISO configuration.",
        )
        self.page.add(self.group)

        clamp_scroll = Gtk.ScrolledWindow()
        clamp_scroll.set_child(self.page)
        clamp_scroll.set_vexpand(True)
        toolbar.set_content(clamp_scroll)
        self.set_content(toolbar)

        self._reload()

    def _reload(self) -> None:
        # clear previous rows
        child = self.group.get_first_child()
        # PreferencesGroup wraps rows; simplest is to rebuild the group
        self.page.remove(self.group)
        self.group = Adw.PreferencesGroup(
            title="Select a project",
            description="Each project is its own git-tracked ISO configuration.",
        )
        self.page.add(self.group)

        paths = config.project_paths()
        if not paths:
            empty = Adw.ActionRow(
                title="No projects yet",
                subtitle="Use “New” to create one, or “Import…” to add an existing folder.",
            )
            self.group.add(empty)
            return

        for path in paths:
            try:
                project = Project(path)
            except OSError:
                continue
            row = Adw.ActionRow(title=project.name)
            subtitle = project.manifest.get("description", "") or str(path)
            row.set_subtitle(subtitle)
            row.set_activatable(True)
            row.add_suffix(Gtk.Image.new_from_icon_name("go-next-symbolic"))
            row.connect("activated", lambda _r, p=project: self.on_open(p))

            remove = Gtk.Button.new_from_icon_name("list-remove-symbolic")
            remove.set_tooltip_text("Remove from list (does not delete files)")
            remove.set_valign(Gtk.Align.CENTER)
            remove.add_css_class("flat")
            remove.connect("clicked", lambda _b, p=path: self._unregister(p))
            row.add_suffix(remove)

            self.group.add(row)

    def _unregister(self, path: Path) -> None:
        config.unregister(path)
        self._reload()

    def _new(self, *_):
        def do(name: str):
            name = name.strip().replace(" ", "-")
            target = config.workspace() / name
            if (target / "archforge.json").exists():
                dialogs.info(self, "Already exists",
                             f"A project named “{name}” already exists.")
                config.register(target)
                self._reload()
                return
            project = Project.create(config.workspace(), name)
            config.register(project.path)
            self.on_open(project)

        dialogs.prompt(
            self, "New project", "e.g. benchmark-iso", do,
            body=f"Created in {config.workspace()}")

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
