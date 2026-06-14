"""Git page: status, commit, and history for the project repo."""
from __future__ import annotations

from gi.repository import Gtk

from .. import dialogs


class GitPage(Gtk.Box):
    def __init__(self, project):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.project = project
        for m in ("top", "bottom", "start", "end"):
            getattr(self, f"set_margin_{m}")(12)

        # header: branch + refresh / init
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.branch_label = Gtk.Label(xalign=0)
        self.branch_label.set_hexpand(True)
        self.branch_label.add_css_class("title-4")
        refresh = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        refresh.set_tooltip_text("Refresh")
        refresh.connect("clicked", lambda *_: self.refresh())
        self.init_btn = Gtk.Button(label="git init")
        self.init_btn.connect("clicked", self._init)
        header.append(self.branch_label)
        header.append(self.init_btn)
        header.append(refresh)
        self.append(header)

        # status
        self.append(self._section_label("Status"))
        self.status_view = self._mono_view()
        self.append(self._scroller(self.status_view, height=140))

        # commit
        commit_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.msg = Gtk.Entry()
        self.msg.set_hexpand(True)
        self.msg.set_placeholder_text("Commit message…")
        self.msg.connect("activate", self._commit)
        commit_btn = Gtk.Button(label="Commit all")
        commit_btn.add_css_class("suggested-action")
        commit_btn.connect("clicked", self._commit)
        commit_row.append(self.msg)
        commit_row.append(commit_btn)
        self.append(commit_row)

        # history
        self.append(self._section_label("History"))
        self.log_view = self._mono_view()
        self.append(self._scroller(self.log_view, height=220, expand=True))

        self.refresh()

    # ---- widgets helpers ----
    @staticmethod
    def _section_label(text: str) -> Gtk.Label:
        lbl = Gtk.Label(label=text, xalign=0)
        lbl.add_css_class("heading")
        return lbl

    @staticmethod
    def _mono_view() -> Gtk.TextView:
        tv = Gtk.TextView()
        tv.set_editable(False)
        tv.set_monospace(True)
        tv.set_left_margin(8)
        tv.set_top_margin(6)
        return tv

    @staticmethod
    def _scroller(child, height, expand=False) -> Gtk.ScrolledWindow:
        sc = Gtk.ScrolledWindow()
        sc.set_child(child)
        sc.set_min_content_height(height)
        sc.set_vexpand(expand)
        sc.add_css_class("card")
        return sc

    # ---- actions ----
    def refresh(self) -> None:
        is_repo = self.project.is_git()
        self.init_btn.set_visible(not is_repo)
        self.branch_label.set_text(f"Branch: {self.project.git_branch()}")
        status = self.project.git_status() or "(clean working tree)"
        self.status_view.get_buffer().set_text(status)
        self.log_view.get_buffer().set_text(self.project.git_log() or "(no history)")

    def _init(self, *_):
        self.project.git_init()
        self.refresh()

    def _commit(self, *_):
        msg = self.msg.get_text().strip()
        if not msg:
            dialogs.info(self, "Commit", "Enter a commit message first.")
            return
        if not self.project.is_git():
            self.project.git_init()
        result = self.project.git_commit_all(msg)
        self.msg.set_text("")
        if result.returncode != 0:
            detail = (result.stdout + result.stderr).strip()
            dialogs.info(self, "Nothing committed", detail or "No changes to commit.")
        self.refresh()
