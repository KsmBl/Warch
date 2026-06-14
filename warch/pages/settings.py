"""Settings page: edit the project manifest and regenerate the build script."""
from __future__ import annotations

from gi.repository import Gtk

from .. import buildscript, dialogs, widgets
from ..project import DISTRO_ORDER, DISTROS


class SettingsPage(Gtk.ScrolledWindow):
    def __init__(self, project):
        super().__init__()
        self.project = project
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{side}")(16)
        self.set_child(box)

        # --- Project ---
        box.append(widgets.heading("Project"))
        meta = widgets.form_grid()
        self.name = Gtk.Entry(text=project.manifest.get("name", ""))
        self.desc = Gtk.Entry(text=project.manifest.get("description", ""))
        widgets.add_field(meta, 0, "Name", self.name)
        widgets.add_field(meta, 1, "Description", self.desc)
        box.append(meta)

        # --- ISO ---
        box.append(widgets.heading("ISO"))
        box.append(widgets.hint(
            "Base distribution and live-system defaults. Changing the "
            "distribution takes full effect after reopening the project."))
        iso = widgets.form_grid()
        self.distro = Gtk.DropDown.new_from_strings(
            [DISTROS[k]["label"] for k in DISTRO_ORDER])
        cur = project.current_distro()
        self.distro.set_selected(DISTRO_ORDER.index(cur) if cur in DISTRO_ORDER else 0)
        self.shell = Gtk.Entry(text=project.manifest.get("default_shell", ""))
        self.shell.set_placeholder_text("blank = profile default")
        widgets.add_field(iso, 0, "Distribution", self.distro)
        widgets.add_field(iso, 1, "Default root shell", self.shell)
        box.append(iso)

        # --- QEMU ---
        box.append(widgets.heading("QEMU"))
        box.append(widgets.hint("Used by “Run in QEMU” on the Build tab."))
        qemu = widgets.form_grid()
        self.qemu_memory = Gtk.Entry(
            text=str(project.manifest.get("qemu_memory", "4G")))
        self.qemu_memory.set_placeholder_text("e.g. 4G, 8192M")
        self.qemu_cpus = Gtk.SpinButton.new_with_range(1, 256, 1)
        self.qemu_cpus.set_value(int(project.manifest.get("qemu_cpus", 4) or 4))
        self.qemu_scale = Gtk.SpinButton.new_with_range(1.0, 4.0, 0.25)
        self.qemu_scale.set_digits(2)
        try:
            self.qemu_scale.set_value(float(project.manifest.get("qemu_scale", 1.0) or 1.0))
        except (TypeError, ValueError):
            self.qemu_scale.set_value(1.0)
        widgets.add_field(qemu, 0, "Memory", self.qemu_memory)
        widgets.add_field(qemu, 1, "CPU count (-smp)", self.qemu_cpus)
        widgets.add_field(qemu, 2, "Display scale (1.0 = native)", self.qemu_scale)
        box.append(qemu)

        # --- Actions ---
        save_btn = Gtk.Button(label="Save")
        save_btn.add_css_class("suggested-action")
        save_btn.connect("clicked", self._save)
        regen_btn = Gtk.Button(label="Regenerate build.sh")
        regen_btn.connect("clicked", self._regen)
        box.append(widgets.button_row(regen_btn, save_btn))

    def _collect(self) -> None:
        distro = DISTRO_ORDER[self.distro.get_selected()]
        # Profile only applies to Arch (the archiso base profile); for Debian
        # the suite comes from the distro definition at build time.
        profile = "releng" if distro == "arch" else ""
        self.project.manifest.update(
            name=self.name.get_text().strip() or self.project.path.name,
            description=self.desc.get_text().strip(),
            distro=distro,
            profile=profile,
            arch=self.project.manifest.get("arch", "x86_64") or "x86_64",
            default_shell=self.shell.get_text().strip(),
            qemu_memory=self.qemu_memory.get_text().strip() or "4G",
            qemu_cpus=int(self.qemu_cpus.get_value()),
            qemu_scale=round(self.qemu_scale.get_value(), 2),
        )

    def _save(self, *_):
        self._collect()
        self.project.save()
        dialogs.info(self, "Saved", "Project settings written to warch.json.")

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
