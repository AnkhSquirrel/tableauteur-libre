"""The lookup API (GET /api/<name>), answered from the installed resources only: a lookup never makes a network
request. Each opens read-only connections, for one request."""
import contextlib

from tableauteur_libre.resources.build import open_ro


class Missing(Exception):
    """A resource the lookup needs is not installed (HTTP 503): the page offers to install it."""

    def __init__(self, rid):
        super().__init__(rid)
        self.rid = rid


class NotFound(Exception):
    """The resource has nothing for this word (HTTP 404)."""


class BadRequest(Exception):
    """The request itself is malformed (HTTP 400)."""


class Store:
    """The installed resources, as the lookups see them."""

    def __init__(self, manager):
        self.manager = manager

    def has(self, rid):
        return self.manager is not None and self.manager.path(rid) is not None

    @contextlib.contextmanager
    def open(self, rid):
        """A read-only connection to `rid`'s database, closed after the block. Raises Missing."""
        path = self.manager.path(rid) if self.manager is not None else None
        if path is None:
            raise Missing(rid)
        db = open_ro(path)
        try:
            yield db
        finally:
            db.close()

    def stamp(self, rid):
        """Changes when `rid` is rebuilt: a key for what is cached from it."""
        path = self.manager.path(rid) if self.manager is not None else None
        if path is None:
            raise Missing(rid)
        stat = path.stat()
        return stat.st_mtime_ns, stat.st_size


def lookups():
    """name -> function(store, query) for GET /api/<name>; query: the parsed query string."""
    from tableauteur_libre.lookup import around, conjugation, definition, examples, quotes, synonyms, usage, words
    return {"resolve": words.resolve_query, "definition": definition.definition_query,
            "conjugation": conjugation.conjugation_query, "synonyms": synonyms.synonyms_query,
            "examples": examples.examples_query, "quotes": quotes.quotes_query, "tatoeba": quotes.tatoeba_query,
            "around": around.around_query, "usage": usage.usage_query}


def lists():
    """name -> function(store) -> text, for GET /api/lists/<name>."""
    from tableauteur_libre.lookup import words
    return {"words": words.word_list}
