"""Distro-aware package search used by the Packages page.

Each search returns a list of (name, info) tuples. Searches shell out to the
local package tool (pacman / apt-cache); the AUR search uses the aurweb RPC.
Everything degrades gracefully: if the tool or network is missing you get an
empty list, and `available()` lets the UI say so up front.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import urllib.parse
import urllib.request

Result = tuple[str, str]  # (package name, short info line)


def _repo_tool(distro: str) -> str | None:
    if distro == "arch":
        return shutil.which("pacman")
    # debian / debian13 -> apt
    return shutil.which("apt-cache")


def available(distro: str) -> bool:
    """Whether package search works for the given distro.

    Arch needs pacman on the host. Debian search works on any host: it uses
    apt-cache when present, otherwise the official package-search website
    (so you can search Debian packages while building on an Arch box).
    """
    if distro == "arch":
        return _repo_tool(distro) is not None
    return True


def search(distro: str, query: str, limit: int = 60,
           suite: str = "") -> list[Result]:
    """Search the distro's official repositories.

    For Debian, falls back to an online search when apt-cache isn't on the
    host. `suite` (e.g. bookworm, trixie) scopes the online search.
    """
    query = query.strip()
    if not query:
        return []
    try:
        if distro == "arch":
            return _search_pacman(query, limit) if _repo_tool(distro) else []
        if _repo_tool(distro):
            return _search_apt(query, limit)
        return _search_apt_online(distro, suite, query, limit)
    except (OSError, subprocess.SubprocessError):
        return []


def load_all(distro: str) -> list[Result] | None:
    """Load the full official package list, for caching in RAM.

    Returns every (name, info) the local package tool knows, or None when the
    distro can only be searched online (no local tool) — the online site is not
    practical to mirror, so callers should keep doing per-query searches there.
    Run this off the UI thread: the listing can be large and takes a moment.
    """
    try:
        if distro == "arch":
            # "." is a regex matching every package; same output format as -Ss.
            return _search_pacman(".", limit=10 ** 9) if _repo_tool(distro) else None
        if _repo_tool(distro):
            return _search_apt(".", limit=10 ** 9)
    except (OSError, subprocess.SubprocessError):
        return None
    return None


def filter_cached(items: list[Result], query: str, limit: int = 60) -> list[Result]:
    """Filter a cached package list in memory, ranked by match quality.

    Name-prefix matches rank first, then name-substring, then description
    matches — so the most relevant packages surface at the top of the list."""
    query = query.strip().lower()
    if not query:
        return []
    starts: list[Result] = []
    contains: list[Result] = []
    in_desc: list[Result] = []
    for name, info in items:
        n = name.lower()
        if n.startswith(query):
            starts.append((name, info))
        elif query in n:
            contains.append((name, info))
        elif query in info.lower():
            in_desc.append((name, info))
        if len(starts) >= limit:
            break
    return (starts + contains + in_desc)[:limit]


def search_aur(query: str, limit: int = 60) -> list[Result]:
    """Search the AUR via the aurweb RPC (Arch only; needs network)."""
    query = query.strip()
    if len(query) < 2:
        return []
    url = ("https://aur.archlinux.org/rpc/?v=5&type=search&by=name-desc&arg="
           + urllib.parse.quote(query))
    try:
        with urllib.request.urlopen(url, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
    except (OSError, ValueError):
        return []
    out: list[Result] = []
    for r in data.get("results", []):
        name = r.get("Name", "")
        if not name:
            continue
        ver = r.get("Version", "")
        desc = (r.get("Description") or "").strip()
        out.append((name, f"{ver} · {desc}" if desc else ver))
    out.sort(key=lambda t: t[0])
    return out[:limit]


def _search_pacman(query: str, limit: int) -> list[Result]:
    proc = subprocess.run(
        ["pacman", "-Ss", query],
        capture_output=True, text=True, timeout=20,
    )
    out: list[Result] = []
    name: str | None = None      # entry awaiting its (optional) description line
    info = ""

    def flush() -> None:
        nonlocal name
        if name is not None:
            out.append((name, info))
            name = None

    for line in proc.stdout.splitlines():
        if line.startswith((" ", "\t")):
            # indented = description for the entry above
            if name is not None:
                desc = line.strip()
                out.append((name, f"{info} · {desc}" if info else desc))
                name = None
        elif "/" in line:
            flush()  # previous entry had no description
            head = line.split(maxsplit=1)          # "repo/name  version [flags]"
            name = head[0].split("/", 1)[1]
            info = (head[1] if len(head) > 1 else "").replace("[installed]", "").strip()
        if len(out) >= limit:
            name = None
            break
    flush()

    seen: set[str] = set()
    uniq: list[Result] = []
    for n, i in out:
        if n not in seen:
            seen.add(n)
            uniq.append((n, i))
    return uniq[:limit]


def _search_apt(query: str, limit: int) -> list[Result]:
    proc = subprocess.run(
        ["apt-cache", "search", query],
        capture_output=True, text=True, timeout=20,
    )
    out: list[Result] = []
    for line in proc.stdout.splitlines():
        if " - " in line:
            name, desc = line.split(" - ", 1)
            out.append((name.strip(), desc.strip()))
        if len(out) >= limit:
            break
    return out


# Result blocks on packages.debian.org look like:
#   <h3>Package vim</h3>
#   ... <a href="/bookworm/vim">bookworm (editors)</a>: Vi IMproved ...
_HIT_RE = re.compile(
    r"<h3>Package\s+([A-Za-z0-9][A-Za-z0-9.+-]*)</h3>(.*?)(?=<h3>|</div>)",
    re.DOTALL,
)
_DESC_RE = re.compile(r"</a>\s*:\s*([^<\n]+)")
_TAG_RE = re.compile(r"<[^>]+>")


def _search_apt_online(distro: str, suite: str, query: str,
                       limit: int) -> list[Result]:
    """Search Debian binary packages via packages.debian.org.

    Best-effort and needs network: returns [] on any error. Used when apt-cache
    isn't installed (e.g. searching Debian packages from an Arch host)."""
    host = "packages.debian.org"
    suite = suite or "bookworm"
    url = (f"https://{host}/search?suite={urllib.parse.quote(suite)}"
           f"&section=all&arch=any&searchon=names"
           f"&keywords={urllib.parse.quote(query)}")
    req = urllib.request.Request(url, headers={"User-Agent": "Warch/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            html = resp.read().decode("utf-8", "replace")
    except (OSError, ValueError):
        return []

    out: list[Result] = []
    seen: set[str] = set()
    for name, block in _HIT_RE.findall(html):
        if name in seen:
            continue
        seen.add(name)
        m = _DESC_RE.search(block)
        desc = _TAG_RE.sub("", m.group(1)).strip() if m else ""
        out.append((name, desc))
        if len(out) >= limit:
            break
    return out
