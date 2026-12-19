"""How many times each word was searched, from every browser that uses this server.

One SQLite file, counts.sqlite3, in the data folder: clearing the history leaves the counts.
Any error here means "not counted", never a failed search.
"""
import sqlite3
from contextlib import closing
from pathlib import Path

_SCHEMA = "CREATE TABLE IF NOT EXISTS searches (word TEXT PRIMARY KEY, count INTEGER NOT NULL)"


class SearchCounts:
    """word -> number of searches. One connection per call: the server is threaded."""

    def __init__(self, folder):
        """Raises sqlite3.Error if the folder, which must exist, cannot be used."""
        self.path = Path(folder) / "counts.sqlite3"
        with closing(self._connect()) as db, db:
            db.execute(_SCHEMA)

    def _connect(self):
        return sqlite3.connect(str(self.path), timeout=5)

    def add(self, word):
        """One more search of `word`. Returns its new count, or None if it failed."""
        try:
            with closing(self._connect()) as db, db:
                # The insert locks the file until the end: no search is lost between two browsers.
                db.execute("INSERT OR IGNORE INTO searches VALUES (?, 0)", (word,))
                db.execute("UPDATE searches SET count = count + 1 WHERE word = ?", (word,))
                return db.execute("SELECT count FROM searches WHERE word = ?", (word,)).fetchone()[0]
        except sqlite3.Error as err:
            print(f"  ERREUR  compte des recherches : {err}")
            return None

    def all(self):
        """{word: count}, the most searched first, or None if it cannot be read."""
        try:
            with closing(self._connect()) as db:
                return dict(db.execute("SELECT word, count FROM searches ORDER BY count DESC, word"))
        except sqlite3.Error as err:
            print(f"  ERREUR  compte des recherches : {err}")
            return None
