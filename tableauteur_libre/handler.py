"""HTTP handler: the page's files from web/, its questions (GET /api/…), the resource manager
(GET, PUT, PATCH and DELETE /resources), and the shared history, counts, order of the sources and settings.

A GET never changes anything and never goes on the network. What changes something is a PUT, a PATCH
or a DELETE: another site open in the browser can send a GET or a POST, but for the other methods the
browser first asks this server (CORS preflight), which does not answer, so only our own page can send them.
"""
import gzip
import json
import urllib.parse
from http.server import BaseHTTPRequestHandler

from tableauteur_libre import __version__
from tableauteur_libre.config import DEFAULT_ALLOWED_HOSTS, MIME_TYPES, PAGE_HEADERS, WEB_DIR, WORD_MAX
from tableauteur_libre.disk import disk_size
from tableauteur_libre.history import History
from tableauteur_libre import lookup
from tableauteur_libre.resources.jobs import Refused, Unknown
from tableauteur_libre.settings import Settings
from tableauteur_libre.sources import NAME_MAX, SourceOrder, is_choice

GZIP_MIN = 1024  # bytes; smaller answers are sent as they are
GZIP_TYPES = ("text/", "application/json", "image/svg+xml")
JSON = "application/json; charset=utf-8"


def host_name(header):
    """Host header -> lower-case name without port ("[::1]:8000" -> "::1")."""
    try:
        return urllib.parse.urlsplit("//" + (header or "")).hostname or ""
    except ValueError:
        return ""


def resource_id(path):
    """"/resources/lexique" -> "lexique"; None for another path."""
    prefix = "/resources/"
    if path.startswith(prefix) and path != "/resources/estimate":
        rid = urllib.parse.unquote(path[len(prefix):])
        return rid if rid and "/" not in rid else None
    return None


def options_of(query):
    """The `opt` of a query, "gutenberg.set=tous" -> {"gutenberg": {"set": "tous"}}. Malformed ones are left out:
    the manager then uses the default."""
    options = {}
    for item in query.get("opt", []):
        key, sep, value = item.partition("=")
        rid, dot, name = key.partition(".")
        if sep and dot and rid and name:
            options.setdefault(rid, {})[name] = value
    return options


class Handler(BaseHTTPRequestHandler):
    server_version = f"TableauteurLibre/{__version__}"
    # Host names the page may be reached by (DNS-rebinding protection); None allows any.
    allowed_hosts = frozenset(DEFAULT_ALLOWED_HOSTS)
    data = None  # the data folder (a Path), for the sizes; None in some tests
    counts = None  # a SearchCounts, or None to count nothing
    history = History()  # the words searched, for all browsers
    sources = SourceOrder()  # the order of preference of the panels' sources
    settings = Settings()  # the server's own settings
    resources = None  # the resource manager (resources/jobs.py, Manager)

    def log_message(self, fmt, *args):  # keep the console quiet: the resource manager logs its own lines
        pass

    def checked_url(self):
        """The requested address, split; None if it was refused (the answer is then sent)."""
        if self.allowed_hosts is not None and host_name(self.headers.get("Host")) not in self.allowed_hosts:
            self.send_text(403, "Hôte refusé")
            return None
        try:
            return urllib.parse.urlsplit(self.path)
        except ValueError:
            self.send_text(400, "Adresse invalide")
            return None

    def route(self, routes):
        """Calls routes[path](query), or answers 404. `query`: the parsed query string."""
        parts = self.checked_url()
        if parts is None:
            return None
        action = routes.get(parts.path)
        if action is None:
            return self.send_text(404, "Introuvable")
        return action(urllib.parse.parse_qs(parts.query))

    def do_GET(self):
        parts = self.checked_url()
        if parts is None:
            return None
        query = urllib.parse.parse_qs(parts.query)
        routes = {
            "/history": lambda q: self.send_history(self.history.all()),
            "/counts": lambda q: self.send_counts(),
            "/sources": lambda q: self.send_json(self.sources.all()),
            "/settings": lambda q: self.send_json(self.settings.all()),
            "/sizes": lambda q: self.send_sizes(),
            "/resources": lambda q: self.manage(lambda m: m.snapshot()),
            "/resources/estimate": lambda q: self.manage(lambda m: m.estimate(q.get("id", []), options_of(q))),
            "/credits": lambda q: self.manage(lambda m: m.credits()),
        }
        if parts.path in routes:
            return routes[parts.path](query)
        if parts.path.startswith("/api/"):
            return self.send_lookup(parts.path[len("/api/"):], query)
        return self.send_static(parts.path)

    def send_lookup(self, name, query):
        """GET /api/<name>?…: a question about a word, answered from the installed resources (lookup/); GET
        /api/lists/<name>: a list the page loads once, as text. 503 with {"error", "missing": id} if a resource it
        needs is not installed; 404 if it has nothing for the word."""
        store = lookup.Store(self.resources)
        try:
            if name.startswith("lists/"):
                make = lookup.lists().get(name[len("lists/"):])
                if make is None:
                    return self.send_text(404, "Introuvable")
                return self.send_text(200, make(store))
            answer = lookup.lookups().get(name)
            if answer is None:
                return self.send_text(404, "Introuvable")
            return self.send_json(answer(store, query))
        except lookup.Missing as err:
            return self.send_json({"error": "Ressource non installée", "missing": err.rid}, 503)
        except lookup.NotFound as err:
            return self.send_json({"error": str(err) or "Introuvable"}, 404)
        except lookup.BadRequest as err:
            return self.send_json({"error": str(err)}, 400)

    def do_PUT(self):
        """PUT /resources?id=…&id=…&opt=<id>.<name>=<value> queues the installation of resources, with their
        missing dependencies, after checking the free space (409 if short). The answer is that of GET /resources."""
        return self.route({
            "/resources": lambda q: self.manage(lambda m: (m.install(q.get("id", []), options_of(q)), m.snapshot())[1]),
        })

    def do_PATCH(self):
        """PATCH /history?word=… is a search of the word: it goes first in the history, and counts one more
        search of it; &verb=0 or 1 also says whether it is a verb. The answer is that of GET /history.
        PATCH /sources?panel=…&order=…&order=…&off=… chooses, for all browsers, the order of preference of a
        panel's sources (one `order` for each) and those never asked (`off`). The answer is that of GET /sources.
        PATCH /settings?name=…&value=0|1 changes a setting of the server. The answer is that of GET /settings.
        PATCH /resources/<id>?action=cancel|retry|resume|update|check acts on one resource; `check` asks its site
        whether a new version is out (the only request to the network besides a download). The answer is that of
        GET /resources, with "check": the result of a check.
        PATCH /resources?action=cancel stops every installation and forgets it, with what it had downloaded (the
        resources installed stay). The answer is that of GET /resources.
        """
        parts = self.checked_url()
        if parts is None:
            return None
        rid = resource_id(parts.path)
        if rid is not None:
            action = urllib.parse.parse_qs(parts.query).get("action", [""])[0]
            return self.manage(lambda m: {**m.snapshot(), "check": m.action(rid, action)})
        routes = {
            "/history": self.change_history,
            "/sources": self.set_sources,
            "/settings": self.set_setting,
            "/resources": self.act_on_all,
        }
        if parts.path not in routes:
            return self.send_text(404, "Introuvable")
        return routes[parts.path](urllib.parse.parse_qs(parts.query))

    def do_DELETE(self):
        """DELETE /history empties the history of all browsers (the counts stay). DELETE /resources/<id> deletes
        an installed resource, or what a stopped installation had downloaded."""
        parts = self.checked_url()
        if parts is None:
            return None
        rid = resource_id(parts.path)
        if rid is not None:
            return self.manage(lambda m: (m.remove(rid), m.snapshot())[1])
        if parts.path == "/history":
            return self.send_history(self.history.clear())
        return self.send_text(404, "Introuvable")

    def act_on_all(self, query):
        if query.get("action", [""])[0] != "cancel":
            return self.send_json({"error": "Action inconnue"}, 400)
        return self.manage(lambda m: (m.cancel_all(), m.snapshot())[1])

    def manage(self, act):
        """Answers with act(manager), as JSON; a refusal is a 409, an unknown resource or option a 400, both with
        {"error": why}."""
        if self.resources is None:
            return self.send_json({"error": "Le gestionnaire de ressources n'est pas démarré."}, 503)
        try:
            value = act(self.resources)
        except Unknown as err:
            return self.send_json({"error": str(err)}, 400)
        except Refused as err:
            return self.send_json({"error": str(err)}, 409)
        return self.send_json(value)

    # The history, the counts, the order of the sources, the settings.

    def send_counts(self):
        """The number of searches of each word, the most searched first."""
        counts = self.counts.all() if self.counts else {}
        if counts is None:
            return self.send_text(500, "Le compte des recherches n'a pas pu être lu")
        return self.send_json(counts)

    def send_history(self, words):
        """{"words": the history, newest first, "counts": as GET /counts}: the page gets both in one request.
        `words` is None if a change to the history could not be saved.
        """
        if words is None:
            return self.send_text(500, "L'historique n'a pas pu être enregistré")
        return self.send_json({"words": words, "counts": (self.counts.all() if self.counts else {}) or {}})

    def change_history(self, query):
        """A search of the word: first in the history, and one more in the counts (a failure there,
        already logged, does not fail the search)."""
        word = query.get("word", [""])[0].strip()
        if not 0 < len(word) <= WORD_MAX:
            return self.send_text(400, "Mot invalide")
        verb = query.get("verb", [None])[0]
        if verb not in (None, "0", "1"):
            return self.send_text(400, "Valeur invalide")
        if self.counts:
            self.counts.add(word)  # first, so that the answer has the new count
        return self.send_history(self.history.add(word, None if verb is None else verb == "1"))

    def set_sources(self, query):
        panel, order, off = query.get("panel", [""])[0], query.get("order", []), query.get("off", [])
        if not 0 < len(panel) <= NAME_MAX or not is_choice(order, off):
            return self.send_text(400, "Ordre invalide")
        if not self.sources.set(panel, order, off):
            return self.send_text(500, "L'ordre des sources n'a pas pu être enregistré")
        return self.send_json(self.sources.all())

    def set_setting(self, query):
        name, value = query.get("name", [""])[0], query.get("value", [""])[0]
        if value not in ("0", "1") or not self.settings.set(name, value == "1"):
            return self.send_text(400, "Réglage invalide")
        return self.send_json(self.settings.all())

    def send_sizes(self):
        """Bytes on disk: "history" (what DELETE /history frees), "counts", "resources" (id -> its database),
        "downloads" (kept, or under way), and "total", the whole data folder."""
        sizes = self.resources.sizes() if self.resources else {"resources": {}, "downloads": 0}
        self.send_json({"history": self.history.size(),
                        "counts": disk_size(self.counts.path) if self.counts else 0,
                        **sizes,
                        "total": disk_size(self.data)})

    # Files and answers.

    def send_static(self, url_path):
        """A file under web/ ("/" is index.html). Anything outside web/ is a 404."""
        rel = urllib.parse.unquote(url_path).lstrip("/") or "index.html"
        root = WEB_DIR.resolve()
        try:
            path = (root / rel).resolve()
            path.relative_to(root)  # ValueError if outside
            ctype = MIME_TYPES[path.suffix.lower()]
            body = path.read_bytes()
        except (KeyError, OSError, ValueError):
            return self.send_text(404, "Introuvable")
        self.send_text(200, body, ctype, PAGE_HEADERS if path.suffix.lower() == ".html" else {})

    def send_json(self, value, status=200):
        self.send_text(status, json.dumps(value, ensure_ascii=False, separators=(",", ":")), JSON)

    def accepts_gzip(self):
        for item in self.headers.get("Accept-Encoding", "").lower().split(","):
            name, _, params = item.partition(";")
            if name.strip() == "gzip":
                return params.replace(" ", "") not in ("q=0", "q=0.0", "q=0.00", "q=0.000")
        return False

    def send_text(self, status, body, ctype="text/plain; charset=utf-8", headers=()):
        """Text (or a file's bytes), gzipped when that is worth it."""
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        headers = dict(headers)
        if len(data) >= GZIP_MIN and ctype.startswith(GZIP_TYPES):
            headers["Vary"] = "Accept-Encoding"
            if self.accepts_gzip():
                headers["Content-Encoding"] = "gzip"
                data = gzip.compress(data, 6)
        self.send_body(status, data, ctype, headers)

    def send_body(self, status, data, ctype, headers):
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            for key, value in {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", **headers}.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the page moved on to another word before this answer arrived
