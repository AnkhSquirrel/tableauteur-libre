"""The server's own settings chosen in the page, for all browsers: settings.json, in the data folder.

Without a folder (tests), they last until the server stops.
"""
import json
import os
import threading
from pathlib import Path

# name -> default value. Each value is a bool for now.
DEFAULTS = {
    "keep_downloads": False,  # keep a resource's raw downloads after a successful build
}


class Settings:
    def __init__(self, folder=None):
        self.path = Path(folder) / "settings.json" if folder else None
        self._lock = threading.Lock()
        self._values = dict(DEFAULTS)  # never changed in place: all() may hand it out
        if self.path:
            try:
                saved = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):  # never saved, or not readable
                return
            if isinstance(saved, dict):
                self._values.update({k: v for k, v in saved.items() if k in DEFAULTS and isinstance(v, bool)})

    def all(self):
        return self._values

    def get(self, name):
        return self._values[name]

    def set(self, name, value):
        """Returns False, and changes nothing, if the name is unknown, the value not a bool, or it cannot be saved."""
        if name not in DEFAULTS or not isinstance(value, bool):
            return False
        with self._lock:
            values = {**self._values, name: value}
            if self.path:
                temp = self.path.with_name(self.path.name + ".tmp")
                try:
                    temp.write_text(json.dumps(values), encoding="utf-8")
                    os.replace(temp, self.path)
                except OSError as err:
                    print(f"  ERREUR  réglages : {err}")
                    return False
            self._values = values
            return True
