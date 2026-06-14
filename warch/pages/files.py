"""Files page: browse and hand-edit the airootfs overlay."""
from __future__ import annotations

import subprocess
from pathlib import Path

from gi.repository import Gtk

from .. import dialogs

_TEXT_HINT = {
    ".sh", ".conf", ".cfg", ".txt", ".fish", ".bash", ".zsh", ".desktop",
    ".service", ".rules", ".list", ".md", ".toml", ".ini", ".xml", ".json",
    ".yaml", ".yml", ".py", ".lua", ".xinitrc", "",
}


class FilesPage(Gtk.Box):
    def __init__(self, project):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.project = project
        self.current: Path | None = None

        # ---- left: toolbar + tree ----
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        left.set_size_request(320, -1)

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        toolbar.set_margin_top(6)
        toolbar.set_margin_bottom(6)
        toolbar.set_margin_start(6)
        toolbar.set_margin_end(6)
        for icon, tip, cb in (
            ("document-new-symbolic", "New file", self._new_file),
            ("folder-new-symbolic", "New folder", self._new_folder),
            ("edit-delete-symbolic", "Delete", self._delete),
            ("view-refresh-symbolic", "Refresh", lambda *_: self._reload()),
        ):
            btn = Gtk.Button.new_from_icon_name(icon)
            btn.set_tooltip_text(tip)
            btn.connect("clicked", cb)
            toolbar.append(btn)
        left.append(toolbar)

        self.store = Gtk.TreeStore(str, str)  # display name, absolute path
        self.tree = Gtk.TreeView(model=self.store)
        self.tree.set_headers_visible(False)
        col = Gtk.TreeViewColumn("Name", Gtk.CellRendererText(), text=0)
        self.tree.append_column(col)
        self.tree.get_selection().connect("changed", self._on_select)
        tree_scroll = Gtk.ScrolledWindow()
        tree_scroll.set_child(self.tree)
        tree_scroll.set_vexpand(True)
        left.append(tree_scroll)
        self.append(left)
        self.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))

        # ---- right: editor ----
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        right.set_hexpand(True)
        ehead = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        ehead.set_margin_top(6)
        ehead.set_margin_bottom(6)
        ehead.set_margin_start(8)
        ehead.set_margin_end(8)
        self.path_label = Gtk.Label(label="No file selected", xalign=0)
        self.path_label.set_hexpand(True)
        self.path_label.add_css_class("dim-label")
        self.path_label.set_ellipsize(3)  # END
        self.save_btn = Gtk.Button(label="Save")
        self.save_btn.add_css_class("suggested-action")
        self.save_btn.set_sensitive(False)
        self.save_btn.connect("clicked", self._save)
        open_btn = Gtk.Button(label="Open externally")
        open_btn.connect("clicked", self._open_external)
        ehead.append(self.path_label)
        ehead.append(open_btn)
        ehead.append(self.save_btn)
        right.append(ehead)

        self.textview = Gtk.TextView()
        self.textview.set_monospace(True)
        self.textview.set_left_margin(8)
        self.textview.set_top_margin(8)
        self.textview.set_sensitive(False)
        text_scroll = Gtk.ScrolledWindow()
        text_scroll.set_child(self.textview)
        text_scroll.set_vexpand(True)
        right.append(text_scroll)
        self.append(right)

        self._reload()

    # ---- tree ----------------------------------------------------------
    def reload(self) -> None:
        """Re-read the airootfs tree from disk (used on tab entry / refresh)."""
        self._reload()

    def _reload(self) -> None:
        self.store.clear()
        root = self.project.airootfs
        root.mkdir(parents=True, exist_ok=True)
        self._add_dir(root, None)
        self.tree.expand_all()

    def _add_dir(self, directory: Path, parent) -> None:
        try:
            entries = sorted(directory.iterdir(),
                             key=lambda p: (p.is_file(), p.name.lower()))
        except OSError:
            return
        for entry in entries:
            label = entry.name + ("/" if entry.is_dir() else "")
            node = self.store.append(parent, [label, str(entry)])
            if entry.is_dir():
                self._add_dir(entry, node)

    def _selected_path(self) -> Path | None:
        model, it = self.tree.get_selection().get_selected()
        if it is None:
            return None
        return Path(model.get_value(it, 1))

    def _on_select(self, _selection) -> None:
        path = self._selected_path()
        if path is None or path.is_dir():
            self._clear_editor()
            return
        self._load_file(path)

    # ---- editor --------------------------------------------------------
    def _clear_editor(self) -> None:
        self.current = None
        self.textview.get_buffer().set_text("")
        self.textview.set_sensitive(False)
        self.save_btn.set_sensitive(False)
        self.path_label.set_text("No file selected")

    def _load_file(self, path: Path) -> None:
        try:
            data = path.read_bytes()
            text = data.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            self.current = None
            self.textview.get_buffer().set_text("")
            self.textview.set_sensitive(False)
            self.save_btn.set_sensitive(False)
            self.path_label.set_text(f"{path.name} — binary or unreadable")
            return
        self.current = path
        self.textview.get_buffer().set_text(text)
        self.textview.set_sensitive(True)
        self.save_btn.set_sensitive(True)
        self.path_label.set_text(str(path.relative_to(self.project.path)))

    def _save(self, *_):
        if self.current is None:
            return
        buf = self.textview.get_buffer()
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
        try:
            self.current.write_text(text)
            self.path_label.set_text(
                str(self.current.relative_to(self.project.path)) + "  (saved)")
        except OSError as e:
            dialogs.info(self, "Save failed", str(e))

    def _open_external(self, *_):
        if self.current is None:
            return
        try:
            subprocess.Popen(["xdg-open", str(self.current)])
        except OSError as e:
            dialogs.info(self, "Could not open", str(e))

    # ---- file ops ------------------------------------------------------
    def _base_dir(self) -> Path:
        """Directory to create new entries in (selected dir, or selection's parent)."""
        sel = self._selected_path()
        if sel is None:
            return self.project.airootfs
        return sel if sel.is_dir() else sel.parent

    def _new_file(self, *_):
        base = self._base_dir()

        def do(name: str):
            target = base / name
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch(exist_ok=False)
            except (OSError, FileExistsError) as e:
                dialogs.info(self, "Could not create file", str(e))
                return
            self._reload()

        dialogs.prompt(
            self, "New file", "relative/path/name",
            do, body=f"Created under {base.relative_to(self.project.path)}/")

    def _new_folder(self, *_):
        base = self._base_dir()

        def do(name: str):
            try:
                (base / name).mkdir(parents=True, exist_ok=False)
            except (OSError, FileExistsError) as e:
                dialogs.info(self, "Could not create folder", str(e))
                return
            self._reload()

        dialogs.prompt(
            self, "New folder", "relative/path/name",
            do, body=f"Created under {base.relative_to(self.project.path)}/")

    def _delete(self, *_):
        path = self._selected_path()
        if path is None:
            return
        rel = path.relative_to(self.project.path)

        def do():
            try:
                if path.is_dir():
                    import shutil
                    shutil.rmtree(path)
                else:
                    path.unlink()
            except OSError as e:
                dialogs.info(self, "Delete failed", str(e))
                return
            if self.current == path:
                self._clear_editor()
            self._reload()

        dialogs.confirm(self, "Delete?", f"Permanently delete {rel}?", do)
