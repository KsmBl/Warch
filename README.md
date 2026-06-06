# ArchForge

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
- **Files** — a tree browser + built-in editor for the `airootfs` overlay; add,
  delete, and hand-edit files.
- **Shell (immersion)** — two modes:
  - *Overlay shell*: a shell rooted at `airootfs/` to edit the files you ship.
  - *Chroot shell*: `sudo arch-chroot` into the fully-populated rootfs from your
    last build — true immersion with every installed package present.
- **Build** — runs the generated `build.sh` (mkarchiso) in the terminal so
  `sudo` can prompt; finds the resulting `out/*.iso`.
- **Git** — status, commit, and history per project.

## Requirements

```bash
sudo pacman -S --needed python-gobject gtk4 libadwaita archiso git vte4
```

- `vte4` provides the GTK4 VTE binding (`Vte-3.91`) used for the **embedded
  terminal**. Without it, shells/builds open in an external terminal window
  instead — everything still works.
- `archiso` is needed on the host to build ISOs.

## Run

```bash
./run.sh
# or
python -m archforge
```

Needs a graphical session (X11/Wayland). On a headless box it won't open.

## Project layout

```
<project>/
  archforge.json        # manifest (name, arch, base profile, default shell)
  packages.extra.txt    # official-repo packages, one per line
  packages.aur.txt      # AUR base-names, one per line (e.g. yay-bin)
  airootfs/             # overlay copied onto the live system
  build.sh              # generated build driver (regenerate from Settings)
  .gitignore            # ignores build artifacts (profile/ work/ out/ aur/)
```

Build artifacts (`profile/`, `work/`, `out/`, `aur/`) are git-ignored.

## Notes

- The default workspace for new projects is `~/Projects/iso-projects`.
- Building requires `sudo` (for `mkarchiso`); you'll be prompted in the terminal.
- The chroot shell only works after a successful build (it needs the populated
  rootfs at `work/<arch>/airootfs`).
