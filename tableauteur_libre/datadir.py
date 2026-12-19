"""The data folder: the resources, the history, the counts and the choices made in the page.

Chosen with --data or TABLEAUTEUR_LIBRE_DATA; by default the user's data folder.
"""
import os
import sys
from pathlib import Path

NAME = "tableauteur-libre"


def default_dir():
    """The user's data folder for the app, by the conventions of the system. Raises RuntimeError without a home."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(base) / NAME


def open_dir(spec):
    """The folder named by `spec` ("" for the default one), created if needed. Raises OSError or RuntimeError."""
    spec = spec.strip()
    folder = Path(os.path.expanduser(spec)) if spec else default_dir()
    folder.mkdir(parents=True, exist_ok=True)
    return folder
