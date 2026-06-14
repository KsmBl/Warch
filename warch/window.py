"""Main project window: a tabbed view over one ISO project."""
from __future__ import annotations

from collections.abc import Callable

from gi.repository import Gdk, Gtk

from .pages import (
    BuildPage,
    DesktopPage,
    FilesPage,
    PackagesPage,
    SettingsPage,
    ShellPage,
)
from .project import Project


class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, app, project: Project, on_switch: Callable[[], None]):
        super().__init__(application=app)
        self.project = project
        self.set_title(f"Warch — {project.name}")
        self.set_default_size(1040, 720)

        notebook = Gtk.Notebook()
        notebook.set_scrollable(True)
        self.notebook = notebook

        self.build_page = BuildPage(project)
        self.files_page = FilesPage(project)
        self.shell_page = ShellPage(project)
        pages = [
            ("Packages", "system-software-install-symbolic", PackagesPage(project)),
            ("Desktop", "video-display-symbolic", DesktopPage(project)),
            ("Files", "folder-symbolic", self.files_page),
            ("Shell", "utilities-terminal-symbolic", self.shell_page),
            ("Build", "media-optical-symbolic", self.build_page),
            ("Settings", "emblem-system-symbolic", SettingsPage(project)),
        ]
        for title, icon, widget in pages:
            notebook.append_page(widget, self._tab_label(title, icon))

        # refresh build/git views when their tab is shown
        notebook.connect("switch-page", self._on_switch_page)

        # "Projects" button lives at the end of the tab bar.
        switch_btn = Gtk.Button(label="Projects")
        switch_btn.set_tooltip_text("Switch project")
        switch_btn.connect("clicked", lambda *_: on_switch())
        notebook.set_action_widget(switch_btn, Gtk.PackType.END)

        # Tab / Shift+Tab cycle through the top tabs. Capture phase so we get the
        # key before the focused widget consumes it for focus traversal.
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)

        self.set_child(notebook)

    def _on_key(self, _ctrl, keyval, _keycode, state) -> bool:
        # Shift+Tab arrives as ISO_Left_Tab; plain Tab is Tab. Ignore when a
        # modifier other than Shift is held (e.g. Ctrl+Tab) so we don't clash.
        mods = state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK)
        if mods:
            return False
        if keyval == Gdk.KEY_Tab:
            forward = True
        elif keyval == Gdk.KEY_ISO_Left_Tab:
            forward = False
        else:
            return False
        # Don't hijack Tab from the embedded terminal — let the shell use it
        # (completion). Only kicks in when the terminal actually has focus.
        if self._focus_in_terminal():
            return False
        n = self.notebook.get_n_pages()
        if n:
            cur = self.notebook.get_current_page()
            self.notebook.set_current_page((cur + (1 if forward else -1)) % n)
        return True

    def _focus_in_terminal(self) -> bool:
        """True when keyboard focus is the embedded VTE terminal (or inside it)."""
        term = getattr(self.shell_page.terminal, "term", None)
        if term is None:
            return False
        widget = self.get_focus()
        while widget is not None:
            if widget is term:
                return True
            widget = widget.get_parent()
        return False

    @staticmethod
    def _tab_label(title: str, icon: str) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.append(Gtk.Image.new_from_icon_name(icon))
        box.append(Gtk.Label(label=title))
        return box

    def _on_switch_page(self, _notebook, page, _index):
        if page is self.build_page:
            self.build_page.refresh()
        elif page is self.files_page:
            # Re-read the airootfs tree so external changes (or other tabs) show.
            self.files_page.reload()
