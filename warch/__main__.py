"""Entry point: `python -m warch`."""
from __future__ import annotations

import sys

import gi

gi.require_version("Gtk", "4.0")

from .app import Warch  # noqa: E402


def main() -> int:
    app = Warch()
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
