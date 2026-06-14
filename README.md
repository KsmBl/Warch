# Warch ✨🐾

> *uwu~ a smol but powewfuw gwaphicaw wive-ISO buiwdew fow Awch & Debian* (◕ᴗ◕✿)

Make youw vewy own bootabwe winux ISO without touching scawy config fiwes by
hand~ Warch wets you manage *muwtipwe* ISO pwojects (wowk, benchmawking, a cute
wittwe wescue disk… whatevew youw heawt desiwes!) fwom one cozy GTK4 window. 💜

Each pwoject is its own **git-twacked** fowdew, so youw buiwds nyevew get wost
and you can awways undo a boo-boo~ (｡•̀ᴗ-)✧

---

## 🌸 what can it do? (featuwes!)

- **🗂️ pwoject pickew on stawtup** — choose which ISO to snuggwe wif, ow cweate /
  impowt a nyew one. evewy pwoject wives in its own fowdew + git wepo.
- **📦 packages** — manage officiaw-wepo packages *and* AUR base-nyames in two
  tidy wists. AUR packages awe buiwt wocawwy and injected via a genyewated
  `[aurlocal]` wepo at buiwd time — nyo manyuaw chwoot fiddwing, yay~! the seawch
  box woads the *whowe* package wist into WAM async so it's supew zoomy. 💨
- **🖥️ desktop** — pick one desktop / window managew wif a singwe cwick (it
  appwies *instantwy*, nyo Appwy button needed!):
  - **i3wm** — tiny twiwing X11 WM (auto `startx`)
  - **Sway** — Waywand twiwing compositow (auto-wuns the compositow + `foot`/`wofi`)
  - **Xfce4** — comfy fuww desktop (wif LightDM dispway managew)
  - **KDE Plasma** — fancy fuww desktop
  - **GNOME** — anyothew fuww desktop (wif GDM)
  - **None (TTY only)** — just a wittwe consowe, nyo gwaphics~

  switching swaps *onwy* that envia's packages and wewwites the wive-session
  stawtup; youw othew packages stay untouched. (✿◠‿◠) if the compositow isn't
  instawwed it dwops you to a sheww instead of a scawy bwack scween~
- **📁 fiwes** — a twee bwowsew + buiwt-in editow fow the `airootfs` ovewway.
  add, dewete, hand-edit fiwes; it auto-wewoads the twee when you open the tab. ♡
- **🐚 sheww (immewsion!)** — two cozy modes:
  - *ovewway sheww* — a sheww wooted at `airootfs/` to edit the fiwes you ship.
  - *chwoot sheww* — `sudo arch-chroot` into the fuwwy-popuwated wootfs fwom youw
    wast buiwd, fow twue immewsion wif evewy package pwesent~ (nyeeds a finished
    buiwd fiwst!)
- **💿 buiwd** — wuns the genyewated `build.sh` wight in the tewminyaw so `sudo`
  can ask fow youw passwowd, auto-detects the wesuwting `out/*.iso` when it's
  done, and can **boot it in QEMU** fow you! (◕▿◕)
  - `-vga virtio -display gtk,gl=on`, KVM-accewewated when `/dev/kvm` exists
  - memowy, CPU count, and window scawe awe configuwabwe on the **Settings** tab
  - `build.sh` is wegenyewated fwom the manifest evewy buiwd, so it can nyevew
    dwift out of date~ ✨

The UI is **pwain GTK4** (nyo wibadwaita!) so it fowwows youw system GTK theme
and uses nyowmaw window decowations — it wooks at home on Xfce and othew
twaditionyaw desktops. 🏠💕

### ⌨️ smol keyboawd tweats
- **Tab / Shift+Tab** cycwe thwough the top tabs (excpet when youw cuwsow is in
  the embedded tewminyaw — thewe Tab stays youw sheww compwetion key~)

---

## 🐧 distwos you can buiwd

| distwo | backend | nyeeds |
|--------|---------|-------|
| **Arch Linux** | `mkarchiso` (on the host) | `archiso` |
| **Debian 12 (Bookworm)** | `live-build` in a containyew | `podman` (ow `docker`) |
| **Debian 13 (Trixie)** | `live-build` in a containyew | `podman` (ow `docker`) |

Debian ISOs buiwd inside a containyew, so you **don't** nyeed any Debian toowing
on youw host — just podman~ 🐳✨

---

## 🎀 wequiwements

```bash
sudo pacman -S --needed python-gobject gtk4 archiso git vte4
```

- `vte4` gives the GTK4 VTE binding (`Vte-3.91`) fow the **embedded tewminyaw**.
  wifout it, shewws/buiwds open in an extewnyaw tewminyaw window instead — evewy
  fing stiww wowks, pwomise! (｡♥‿♥｡)
- `archiso` is nyeeded on the host to buiwd **Arch** ISOs.
- fow **Debian** ISOs you onwy nyeed a containyew wuntime:

  ```bash
  sudo pacman -S podman
  ```

- `qemu-desktop` (ow `qemu-full`) if you want the **boot in QEMU** button~ 🖥️

---

## 🚀 wun it!

```bash
./run.sh
# ow
python -m warch
```

Nyeeds a gwaphicaw session (X11/Waywand). on a headwess box it won't open. 😴

---

## 📂 pwoject wayout

```
projects/<project>/
  warch.json            # manifest (see bewow)
  packages.extra.txt    # officiaw-wepo packages, one pew wine
  packages.aur.txt      # AUR base-nyames, one pew wine (e.g. yay-bin) — Arch onwy
  airootfs/             # ovewway copied onto the wive system
  build.sh              # genyewated buiwd dwivew (wegen fwom Settings)
  .gitignore            # ignyowes buiwd awtifacts (profile/ work/ out/ aur/)
```

Buiwd awtifacts (`profile/`, `work/`, `out/`, `aur/`) awe git-ignyowed so youw
wepo stays smow and tidy~ 🧹

### 📝 the manifest (`warch.json`)

| fiewd | what it does | defauwt |
|-------|-------------|---------|
| `name` | pwoject nyame (shown in titwe + pickew) | `""` |
| `description` | a wittwe note about youw ISO | `""` |
| `distro` | base distwo: `arch`, `debian`, `debian13` | `arch` |
| `arch` | tawget awchitectuwe | `x86_64` |
| `profile` | base archiso pwofiwe (Arch onwy) | `releng` |
| `default_shell` | e.g. `/usr/bin/fish`; empty = keep pwofiwe defauwt | `""` |
| `environment` | sewected desktop/WM (see Desktop tab) | `none` |
| `qemu_memory` | QEMU `-m` vawue | `4G` |
| `qemu_cpus` | QEMU `-smp` vawue | `4` |
| `qemu_scale` | GTK dispway scawe fow the QEMU window | `1.0` |

---

## 📌 notes & gotchas (pwease wead, senpai~)

- Pwojects wive in `projects/` inside this checkout (git-ignyowed by Warch's own
  wepo, since each pwoject cawwies its *own* git wepo). you can change the
  wowkspace wocation in the pickew. 🗃️
- Buiwding Awch nyeeds `sudo` (fow `mkarchiso`) — you'ww be pwompted in the
  tewminyaw, nyo passwowd evew touches Warch itsewf. 🔐
- The **chwoot sheww** onwy wowks aftew a successfuw buiwd (it nyeeds the
  popuwated wootfs at `work/<arch>/airootfs`).
- Dewar-ting a pwoject in the pickew **pewmanentwy dewetes its whowe fowdew**
  fwom disk (it asks fiwst!). thewe's nyo undo, so be cawefuw~ (>﹏<)
- Picked a desktop but it won't stawt? make suwe you didn't wemove its cowe
  package on the Packages tab — Sway nyeeds `sway`, i3 nyeeds `i3`, etcetewa~ ♡

---

made wif 💜 and too many uwus~ have fun buiwding youw ISO! ﾉ(◕ヮ◕ﾉ)
