"""The words searched, shown in the page's header: one list for all browsers, newest first.

Kept in history.json, in the data folder. Without a folder (tests), it lasts until the server stops.
"""
import json
import os
import threading
from pathlib import Path

from tableauteur_libre.config import HISTORY_MAX, WORD_MAX


def _is_entry(entry):
    """A saved {"word": …, "verb": …}: verb is True, False, or None while not known."""
    if not isinstance(entry, dict):
        return False
    word, verb = entry.get("word"), entry.get("verb")
    return isinstance(word, str) and 0 < len(word) <= WORD_MAX and (verb is None or isinstance(verb, bool))


class History:
    """A change returns the new list, or None, and changes nothing, if it cannot be saved."""

    def __init__(self, folder=None):
        self.path = Path(folder) / "history.json" if folder else None
        self._lock = threading.Lock()  # the server is threaded: one change after the other
        self._words = []  # never changed in place: all() may hand it out
        if self.path:
            try:
                saved = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):  # never saved, or not readable
                return
            if isinstance(saved, list):
                self._words = [{"word": e["word"], "verb": e.get("verb")} for e in saved if _is_entry(e)][:HISTORY_MAX]

    def all(self):
        return self._words

    def add(self, word, verb=None):
        """Puts `word` first; a word already there moves to the front.

        `verb`: whether it is one, or None if not known, and it stays as it was.
        """
        def change(words):
            old = next((e for e in words if e["word"] == word), None)
            known = old["verb"] if verb is None and old else verb
            return [{"word": word, "verb": known}, *(e for e in words if e is not old)][:HISTORY_MAX]
        return self._change(change)

    def clear(self):
        return self._change(lambda words: [])

    def size(self):
        """Bytes of the saved list, what clear() would free; 0 if empty."""
        words = self._words
        return len(self._encode(words)) if words else 0

    @staticmethod
    def _encode(words):
        return json.dumps(words, ensure_ascii=False).encode("utf-8")

    def _change(self, change):
        with self._lock:
            words = change(self._words)
            if self.path and words != self._words:
                temp = self.path.with_name(self.path.name + ".tmp")
                try:
                    temp.write_bytes(self._encode(words))
                    os.replace(temp, self.path)  # the old list or the new one, never half of one
                except OSError as err:
                    print(f"  ERREUR  historique : {err}")
                    return None
            self._words = words
            return words
