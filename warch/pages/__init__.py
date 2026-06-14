"""UI pages for the Warch main window."""
from .packages import PackagesPage
from .desktop import DesktopPage
from .files import FilesPage
from .shell import ShellPage
from .build import BuildPage
from .settings import SettingsPage

__all__ = [
    "PackagesPage",
    "DesktopPage",
    "FilesPage",
    "ShellPage",
    "BuildPage",
    "SettingsPage",
]
