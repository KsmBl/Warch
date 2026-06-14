"""Packages page: edit the package sets, with inline repo/AUR search."""
from __future__ import annotations

import threading
from collections.abc import Callable

from gi.repository import GLib, Gtk

from .. import pkgsearch
from ..project import DISTROS

SearchFn = Callable[[str], list[tuple[str, str]]]


class _PackageCache:
    """Caches the full official package list in RAM for instant searching.

    On creation it loads the whole listing on a background thread (so the UI
    never blocks). Until that finishes — and for distros that can only be
    searched online — `search()` falls back to the live per-query search."""

    def __init__(self, distro: str, live_fn: SearchFn):
        self.live_fn = live_fn
        self._all: list[tuple[str, str]] | None = None
        threading.Thread(target=self._load, args=(distro,), daemon=True).start()

    def _load(self, distro: str) -> None:
        # Assigned as one reference write; readers see either old or new (GIL).
        self._all = pkgsearch.load_all(distro)

    def search(self, query: str) -> list[tuple[str, str]]:
        cached = self._all
        if cached is not None:
            return pkgsearch.filter_cached(cached, query)
        return self.live_fn(query)


class _ListEditor(Gtk.Box):
    """A chosen-package list with an inline, search-as-you-type add bar.

    Layout (top to bottom): the chosen packages, then live search results just
    above the input bar. Typing searches automatically; clicking a result adds
    it; Enter / Add adds whatever is typed (for names that don't show up)."""

    def __init__(self, title: str, subtitle: str, items: list[str],
                 on_change: Callable[[list[str]], None],
                 search_fn: SearchFn | None = None, search_enabled: bool = True,
                 search_hint: str = ""):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.on_change = on_change
        self.search_fn = search_fn if search_enabled else None
        self._gen = 0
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

        # --- chosen packages -------------------------------------------------
        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.MULTIPLE)
        self.listbox.add_css_class("boxed-list")
        scroller = Gtk.ScrolledWindow()
        scroller.set_child(self.listbox)
        scroller.set_vexpand(True)
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.append(scroller)

        # --- live search results (above the input bar) -----------------------
        self.status = Gtk.Label(xalign=0)
        self.status.add_css_class("dim-label")
        self.status.set_visible(False)
        self.append(self.status)

        self.results = Gtk.ListBox()
        self.results.set_selection_mode(Gtk.SelectionMode.NONE)
        self.results.add_css_class("boxed-list")
        self.results.connect("row-activated", self._on_result_activated)
        self.results_scroller = Gtk.ScrolledWindow()
        self.results_scroller.set_child(self.results)
        self.results_scroller.set_min_content_height(170)
        self.results_scroller.set_max_content_height(170)
        self.results_scroller.set_policy(
            Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.results_scroller.set_visible(False)
        self.append(self.results_scroller)

        # --- input bar -------------------------------------------------------
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.entry = Gtk.SearchEntry()
        self.entry.set_hexpand(True)
        if self.search_fn is not None:
            self.entry.set_placeholder_text("type to search, or add a name…")
            # SearchEntry debounces "search-changed" for us.
            self.entry.connect("search-changed", self._search)
        else:
            self.entry.set_placeholder_text("package name…")
            if search_hint:
                self.entry.set_tooltip_text(search_hint)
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

    # ---- chosen list ----------------------------------------------------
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

    def _add_name(self, name: str) -> None:
        name = name.strip()
        if name and name not in self.items():
            self._append_row(name)
            self.on_change(self.items())

    def _add(self, *_):
        self._add_name(self.entry.get_text())
        self.entry.set_text("")  # also clears the results list

    def _remove(self, *_):
        for row in list(self.listbox.get_selected_rows()):
            self.listbox.remove(row)
        self.on_change(self.items())

    # ---- live search ----------------------------------------------------
    def _clear_results(self) -> None:
        child = self.results.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.results.remove(child)
            child = nxt

    def _search(self, *_):
        query = self.entry.get_text().strip()
        self._gen += 1
        gen = self._gen
        if not query or self.search_fn is None:
            self._clear_results()
            self.results_scroller.set_visible(False)
            self.status.set_visible(False)
            return
        self.status.set_text("Searching…")
        self.status.set_visible(True)

        def work():
            try:
                res = self.search_fn(query)
            except Exception:
                res = []
            GLib.idle_add(self._show_results, query, res, gen)

        threading.Thread(target=work, daemon=True).start()

    def _show_results(self, query: str, results: list[tuple[str, str]],
                      gen: int) -> bool:
        if gen != self._gen:  # superseded by a newer keystroke
            return GLib.SOURCE_REMOVE
        self._clear_results()
        if not results:
            self.status.set_text(f"No results for “{query}”.")
            self.status.set_visible(True)
            self.results_scroller.set_visible(False)
            return GLib.SOURCE_REMOVE

        chosen = set(self.items())
        self.status.set_text(f"{len(results)} result(s) — click to add.")
        self.status.set_visible(True)
        for name, info in results:
            row = Gtk.ListBoxRow()
            cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            for m in ("top", "bottom", "start", "end"):
                getattr(cell, f"set_margin_{m}")(8)
            title = Gtk.Label(label=name, xalign=0)
            title.add_css_class("heading")
            cell.append(title)
            if info:
                desc = Gtk.Label(label=info, xalign=0)
                desc.add_css_class("dim-label")
                desc.set_wrap(True)
                cell.append(desc)
            row.set_child(cell)
            row.pkg_name = name  # type: ignore[attr-defined]
            if name in chosen:
                row.set_sensitive(False)  # already added
            self.results.append(row)
        self.results_scroller.set_visible(True)
        return GLib.SOURCE_REMOVE

    def _on_result_activated(self, _listbox, row):
        name = getattr(row, "pkg_name", "")
        self._add_name(name)
        row.set_sensitive(False)


class PackagesPage(Gtk.Box):
    def __init__(self, project):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.project = project
        distro = project.current_distro()
        d = DISTROS[distro]
        suite = d.get("suite", "")
        repo_search_ok = pkgsearch.available(distro)

        # Cache the full official list in RAM (loaded async) so searching is an
        # in-memory filter rather than a subprocess/network call per keystroke.
        cache = _PackageCache(
            distro, live_fn=lambda q: pkgsearch.search(distro, q, suite=suite))

        official = _ListEditor(
            d["pkglabel"],
            d["pkghint"],
            project.official_packages(),
            project.set_official_packages,
            search_fn=cache.search,
            search_enabled=repo_search_ok,
            search_hint=f"Package search needs the {distro} package tool on this host.",
        )
        official.set_hexpand(True)
        self.append(official)

        if project.uses_aur():
            aur = _ListEditor(
                "AUR packages",
                "Base-names from the AUR. Built locally and injected at build time "
                "(e.g. yay-bin).",
                project.aur_packages(),
                project.set_aur_packages,
                search_fn=(lambda q: pkgsearch.search_aur(q)),
                search_enabled=True,
            )
            aur.set_hexpand(True)
            self.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
            self.append(aur)
