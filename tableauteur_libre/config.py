"""Settings that do not change while the server runs."""
from pathlib import Path

from tableauteur_libre import __version__

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"

# Where the server listens. Overridden by --host/--port or TABLEAUTEUR_LIBRE_HOST/TABLEAUTEUR_LIBRE_PORT.
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
# Host names the page may be reached by. Overridden by TABLEAUTEUR_LIBRE_ALLOWED_HOSTS.
DEFAULT_ALLOWED_HOSTS = ("127.0.0.1", "localhost", "::1")

# The project's public repository: named in the User-Agent of every download, and in "Crédits" (the AGPL
# asks that the users of a server can get its source code).
REPOSITORY = "https://github.com/AnkhSquirrel/tableauteur-libre"
USER_AGENT = f"TableauteurLibre/{__version__} (+{REPOSITORY})"

# Security headers of the page: it loads nothing from other origins, and no other site can frame it.
PAGE_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; "
        "frame-ancestors 'none'; form-action 'self'"
    ),
    "Referrer-Policy": "no-referrer",
    "X-DNS-Prefetch-Control": "off",
    "X-Content-Type-Options": "nosniff",
}

WORD_MAX = 100  # characters; a longer word is not counted (counts.py), nor kept in the history
HISTORY_MAX = 30  # words of the shared history (history.py)

# Content types of the files served from web/.
MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}
