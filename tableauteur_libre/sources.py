"""The order of preference of each panel's sources, as chosen in the settings menu.

One for all browsers, kept in sources.json, in the data folder. Without a folder (tests), it lasts
until the server stops.
The sources themselves are the page's business (web/js/config.js): here they are only names.
"""
import json
import os
import threading
from pathlib import Path

PANELS_MAX = 20
SOURCES_MAX = 20  # of one panel
NAME_MAX = 50  # characters, of a panel or a source


def _are_names(names):
    return (isinstance(names, list) and len(names) <= SOURCES_MAX
            and all(isinstance(name, str) and 0 < len(name) <= NAME_MAX for name in names)
            and len(set(names)) == len(names))


def is_choice(order, off):
    """`order`: all the sources of a panel, the preferred first. `off`: those never asked, not all of them."""
    return _are_names(order) and _are_names(off) and set(off) < set(order)


class SourceOrder:
    """`all()`: {panel: {"order": [source, …], "off": [source, …]}}, for the panels where a choice was made."""

    def __init__(self, folder=None):
        self.path = Path(folder) / "sources.json" if folder else None
        self._lock = threading.Lock()  # the server is threaded: one change after the other
        self._panels = {}  # never changed in place: all() may hand it out
        if self.path:
            try:
                saved = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):  # never chosen, or not readable
                return
            if isinstance(saved, dict):
                self._panels = {panel: {"order": choice["order"], "off": choice["off"]}
                                for panel, choice in saved.items()
                                if isinstance(choice, dict) and is_choice(choice.get("order"), choice.get("off"))}

    def all(self):
        return self._panels

    def set(self, panel, order, off):
        """Returns False, and changes nothing, if the choice cannot be saved."""
        with self._lock:
            panels = {**self._panels, panel: {"order": order, "off": off}}
            if len(panels) > PANELS_MAX:
                return False
            if self.path:
                temp = self.path.with_name(self.path.name + ".tmp")
                try:
                    temp.write_text(json.dumps(panels, ensure_ascii=False), encoding="utf-8")
                    os.replace(temp, self.path)  # the old choices or the new ones, never half of them
                except OSError as err:
                    print(f"  ERREUR  ordre des sources : {err}")
                    return False
            self._panels = panels
            return True
