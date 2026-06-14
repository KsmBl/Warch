"""Main project window: a tabbed view over one ISO project."""
from __future__ import annotations

from collections.abc import Callable

from gi.repository import Adw, Gtk

from .pages import (
    BuildPage,
    FilesPage,
    GitPage,
    PackagesPage,
    SettingsPage,
    ShellPage,
)
from .project import Project


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app, project: Project, on_switch: Callable[[], None]):
        super().__init__(application=app)
        self.project = project
        self.set_title(f"ArchForge — {project.name}")
        self.set_default_size(1040, 720)

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()

        switch_btn = Gtk.Button(label="Projects")
        switch_btn.set_tooltip_text("Switch project")
        switch_btn.connect("clicked", lambda *_: on_switch())
        header.pack_start(switch_btn)

        self.stack = Adw.ViewStack()
        self.build_page = BuildPage(project)
        self.git_page = GitPage(project)
        pages = [
            ("packages", "Packages", "system-software-install-symbolic", PackagesPage(project)),
            ("files", "Files", "folder-symbolic", FilesPage(project)),
            ("shell", "Shell", "utilities-terminal-symbolic", ShellPage(project)),
            ("build", "Build", "media-optical-symbolic", self.build_page),
            ("git", "Git", "emblem-shared-symbolic", self.git_page),
            ("settings", "Settings", "emblem-system-symbolic", SettingsPage(project)),
        ]
        for name, title, icon, widget in pages:
            page = self.stack.add_titled(widget, name, title)
            page.set_icon_name(icon)

        # refresh build/git views when their tab is shown
        self.stack.connect("notify::visible-child-name", self._on_tab_changed)

        switcher = Adw.ViewSwitcher()
        switcher.set_stack(self.stack)
        switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        toolbar.add_top_bar(header)
        toolbar.set_content(self.stack)

        switcher_bar = Adw.ViewSwitcherBar()
        switcher_bar.set_stack(self.stack)
        toolbar.add_bottom_bar(switcher_bar)

        self.set_content(toolbar)

    def _on_tab_changed(self, *_):
        name = self.stack.get_visible_child_name()
        if name == "build":
            self.build_page.refresh()
        elif name == "git":
            self.git_page.refresh()
