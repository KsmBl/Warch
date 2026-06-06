"""UI pages for the ArchForge main window."""
from .packages import PackagesPage
from .files import FilesPage
from .shell import ShellPage
from .build import BuildPage
from .gitpage import GitPage
from .settings import SettingsPage

__all__ = [
    "PackagesPage",
    "FilesPage",
    "ShellPage",
    "BuildPage",
    "GitPage",
    "SettingsPage",
]
