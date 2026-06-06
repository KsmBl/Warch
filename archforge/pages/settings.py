"""Settings page: edit the project manifest and regenerate the build script."""
from __future__ import annotations

from gi.repository import Adw, Gtk

from .. import buildscript, dialogs


class SettingsPage(Adw.PreferencesPage):
    def __init__(self, project):
        super().__init__()
        self.project = project

        meta = Adw.PreferencesGroup(title="Project")
        self.name = Adw.EntryRow(title="Name")
        self.name.set_text(project.manifest.get("name", ""))
        self.desc = Adw.EntryRow(title="Description")
        self.desc.set_text(project.manifest.get("description", ""))
        meta.add(self.name)
        meta.add(self.desc)
        self.add(meta)

        iso = Adw.PreferencesGroup(
            title="ISO",
            description="Base archiso profile and live-system defaults.",
        )
        self.profile = Adw.EntryRow(title="Base profile (releng / baseline)")
        self.profile.set_text(project.manifest.get("profile", "releng"))
        self.arch = Adw.EntryRow(title="Architecture")
        self.arch.set_text(project.manifest.get("arch", "x86_64"))
        self.shell = Adw.EntryRow(title="Default root shell (blank = profile default)")
        self.shell.set_text(project.manifest.get("default_shell", ""))
        iso.add(self.profile)
        iso.add(self.arch)
        iso.add(self.shell)
        self.add(iso)

        actions = Adw.PreferencesGroup()
        save_row = Adw.ActionRow(title="Save changes",
                                 subtitle="Write the manifest to archforge.json")
        save_btn = Gtk.Button(label="Save")
        save_btn.set_valign(Gtk.Align.CENTER)
        save_btn.add_css_class("suggested-action")
        save_btn.connect("clicked", self._save)
        save_row.add_suffix(save_btn)
        actions.add(save_row)

        regen_row = Adw.ActionRow(
            title="Regenerate build.sh",
            subtitle="Overwrite build.sh from the current manifest",
        )
        regen_btn = Gtk.Button(label="Regenerate")
        regen_btn.set_valign(Gtk.Align.CENTER)
        regen_btn.connect("clicked", self._regen)
        regen_row.add_suffix(regen_btn)
        actions.add(regen_row)
        self.add(actions)

    def _collect(self) -> None:
        self.project.manifest.update(
            name=self.name.get_text().strip() or self.project.path.name,
            description=self.desc.get_text().strip(),
            profile=self.profile.get_text().strip() or "releng",
            arch=self.arch.get_text().strip() or "x86_64",
            default_shell=self.shell.get_text().strip(),
        )

    def _save(self, *_):
        self._collect()
        self.project.save()
        dialogs.info(self, "Saved", "Project settings written to archforge.json.")

    def _regen(self, *_):
        self._collect()
        self.project.save()

        def do_regen():
            buildscript.write(self.project)
            dialogs.info(self, "Regenerated", "build.sh rewritten from the manifest.")

        dialogs.confirm(
            self, "Regenerate build.sh?",
            "This overwrites build.sh with a fresh copy generated from the "
            "manifest. Any manual edits to build.sh will be lost.",
            do_regen,
        )
