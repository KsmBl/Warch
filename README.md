# Warch

A graphical Arch live-ISO builder. Manage multiple ISO projects (work,
benchmarking, …) — each its own **git-tracked** archiso configuration — from a
GTK4 UI: edit the package set, hand-edit the `airootfs` overlay, drop into an
immersion shell rooted in your image, and build the ISO.

## Features

- **Project picker on startup** — pick which ISO you want to work on, or create
  / import one. Each project lives in its own folder and git repo.
- **Packages** — manage official-repo packages and AUR base-names in two lists.
  AUR packages are built locally and injected via a generated `[aurlocal]` repo
  at build time (no manual chroot fiddling).
- **Desktop** — pick one desktop / window manager (i3wm, Sway, Xfce4, KDE
  Plasma, GNOME, or None). Applying swaps that environment's packages and
  rewrites the live-session startup (X11 WMs auto-`startx`, Wayland WMs auto-run
  the compositor, full desktops enable a display manager). Your other packages
  are left untouched.
- **Files** — a tree browser + built-in editor for the `airootfs` overlay; add,
  delete, and hand-edit files.
- **Shell (immersion)** — two modes:
  - *Overlay shell*: a shell rooted at `airootfs/` to edit the files you ship.
  - *Chroot shell*: `sudo arch-chroot` into the fully-populated rootfs from your
    last build — true immersion with every installed package present.
- **Build** — runs the generated `build.sh` in the terminal so `sudo` can
  prompt, auto-detects the resulting `out/*.iso` when the build finishes, and
  can **boot it in QEMU** (`-vga virtio -display gtk,gl=on`, KVM-accelerated
  when `/dev/kvm` is available). Memory, CPU count, and window scale are
  configurable on the Settings tab. `build.sh` is regenerated from the manifest
  on every build, so it can never drift out of date.

The UI is plain GTK4 (no libadwaita): it follows your system GTK theme and uses
normal server-side window decorations, so it looks at home on Xfce and other
traditional desktops. Projects are still git-tracked on disk.

## Requirements

```bash
sudo pacman -S --needed python-gobject gtk4 archiso git vte4
```

- `vte4` provides the GTK4 VTE binding (`Vte-3.91`) used for the **embedded
  terminal**. Without it, shells/builds open in an external terminal window
  instead — everything still works.
- `archiso` is needed on the host to build **Arch** ISOs.
- **Debian / Ubuntu** ISOs build with `live-build` inside a container, so they
  don't need any Debian tooling on the host — just `podman` (or `docker`):

  ```bash
  sudo pacman -S podman
  ```

## Run

```bash
./run.sh
# or
python -m warch
```

Needs a graphical session (X11/Wayland). On a headless box it won't open.

## Project layout

```
projects/<project>/
  warch.json            # manifest (name, arch, profile, shell, environment)
  packages.extra.txt    # official-repo packages, one per line
  packages.aur.txt      # AUR base-names, one per line (e.g. yay-bin)
  airootfs/             # overlay copied onto the live system
  build.sh              # generated build driver (regenerate from Settings)
  .gitignore            # ignores build artifacts (profile/ work/ out/ aur/)
```

Build artifacts (`profile/`, `work/`, `out/`, `aur/`) are git-ignored.

## Notes

- Projects are stored in `projects/` inside this checkout (git-ignored by the
  tool's own repo, since each project carries its own git repo). You can change
  the workspace location in the picker.
- Building requires `sudo` (for `mkarchiso`); you'll be prompted in the terminal.
- The chroot shell only works after a successful build (it needs the populated
  rootfs at `work/<arch>/airootfs`).
