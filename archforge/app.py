"""The Adw.Application wiring the picker to the main window."""
from __future__ import annotations

from gi.repository import Adw

from . import __app_id__, config
from .picker import ProjectPicker
from .project import Project
from .window import MainWindow


class ArchForge(Adw.Application):
    def __init__(self):
        super().__init__(application_id=__app_id__)
        self.picker: ProjectPicker | None = None
        self.win: MainWindow | None = None

    def do_activate(self):
        self.show_picker()

    def show_picker(self) -> None:
        self.picker = ProjectPicker(self, self.open_project)
        self.picker.present()

    def open_project(self, project: Project) -> None:
        config.register(project.path)
        if self.picker is not None:
            self.picker.close()
            self.picker = None
        self.win = MainWindow(self, project, self.back_to_picker)
        self.win.present()

    def back_to_picker(self) -> None:
        if self.win is not None:
            self.win.close()
            self.win = None
        self.show_picker()
