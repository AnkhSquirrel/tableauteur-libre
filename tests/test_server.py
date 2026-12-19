"""Tests of the server. They never use the network, and need nothing but Python:

    python3 -m unittest discover -s tests
"""
import contextlib
import gzip
import http.client
import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from fileserver import FileServer

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tableauteur_libre import handler  # noqa: E402
from tableauteur_libre.app import allowed_hosts, parse_args  # noqa: E402
from tableauteur_libre.config import HISTORY_MAX, WEB_DIR, WORD_MAX  # noqa: E402
from tableauteur_libre.counts import SearchCounts  # noqa: E402
from tableauteur_libre.datadir import default_dir, open_dir  # noqa: E402
from tableauteur_libre.history import History  # noqa: E402
from tableauteur_libre.resources.catalog import File, Licence, Resource  # noqa: E402
from tableauteur_libre.resources.jobs import Manager  # noqa: E402
from tableauteur_libre.settings import Settings  # noqa: E402
from tableauteur_libre.sources import SourceOrder  # noqa: E402


def entry(word, verb=None):
    return {"word": word, "verb": verb}


class SharedHistory(unittest.TestCase):
    def test_newest_first(self):
        history = History()
        history.add("maison")
        history.add("prendre")
        self.assertEqual(history.add("maison", False), [entry("maison", False), entry("prendre")])
        history.add("prendre", True)
        self.assertEqual(history.add("maison"), [entry("maison", False), entry("prendre", True)])  # colour kept
        for n in range(HISTORY_MAX + 5):
            history.add(f"mot{n}")
        self.assertEqual(len(history.all()), HISTORY_MAX)
        self.assertEqual(history.all()[0], entry(f"mot{HISTORY_MAX + 4}"))

    def test_kept_in_the_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            history = History(folder)
            self.assertEqual((history.all(), history.size()), ([], 0))
            history.add("s'évanouir", True)
            self.assertEqual(History(folder).all(), [entry("s'évanouir", True)])
            self.assertEqual(history.size(), history.path.stat().st_size)
            self.assertEqual(history.clear(), [])
            self.assertEqual((History(folder).all(), history.size()), ([], 0))

    def test_unreadable_entries_are_left_out(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "history.json"
            for text in ("", "abc", "{}", "3"):
                path.write_text(text)
                self.assertEqual(History(folder).all(), [], text)
            path.write_text(json.dumps([entry("maison"), "seul", entry(""), entry(3), entry("a", "oui"),
                                        entry("a" * (WORD_MAX + 1)), entry("lit", False)]))
            self.assertEqual(History(folder).all(), [entry("maison"), entry("lit", False)])

    def test_not_saved(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            history = History(Path(folder) / "gone")
            self.assertIsNone(history.add("maison"))
            self.assertEqual(history.all(), [])


class Sources(unittest.TestCase):
    ORDER, OFF = ["Thésaurus", "Wiktionnaire", "WOLF"], ["WOLF"]
    CHOSEN = {"syn": {"order": ORDER, "off": OFF}}

    def test_kept_in_the_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(SourceOrder(folder).all(), {})
            self.assertTrue(SourceOrder(folder).set("syn", self.ORDER, self.OFF))
            self.assertEqual(SourceOrder(folder).all(), self.CHOSEN)

    def test_unreadable_choices_are_left_out(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sources.json"
            for text in ("", "abc", "[]", "3", '{"syn": 3}', '{"syn": {}}', '{"syn": {"order": ["a"]}}',
                         '{"syn": {"order": ["a", ["b"]], "off": []}}', '{"syn": {"order": ["a"], "off": ["a"]}}'):
                path.write_text(text)
                self.assertEqual(SourceOrder(folder).all(), {}, text)
            path.write_text(json.dumps({"def": 3, **self.CHOSEN}))
            self.assertEqual(SourceOrder(folder).all(), self.CHOSEN)

    def test_not_saved(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            order = SourceOrder(Path(folder) / "gone")
            self.assertFalse(order.set("syn", self.ORDER, self.OFF))
            self.assertEqual(order.all(), {})


class ServerSettings(unittest.TestCase):
    def test_kept_in_the_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(Settings(folder).all(), {"keep_downloads": False})
            self.assertTrue(Settings(folder).set("keep_downloads", True))
            self.assertTrue(Settings(folder).get("keep_downloads"))

    def test_refused(self):
        settings = Settings()
        for name, value in (("keep_downloads", 1), ("keep_downloads", "1"), ("other", True)):
            self.assertFalse(settings.set(name, value), (name, value))
        self.assertEqual(settings.all(), {"keep_downloads": False})

    def test_unreadable_values_are_left_out(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "settings.json").write_text('{"keep_downloads": "oui", "other": true}')
            self.assertEqual(Settings(folder).all(), {"keep_downloads": False})


class DataFolder(unittest.TestCase):
    def test_default(self):
        with mock.patch.dict("os.environ", {"XDG_DATA_HOME": "/tmp/xdg", "LOCALAPPDATA": "C:/Local"}):
            folder = default_dir()
        self.assertEqual(folder.name, "tableauteur-libre")

    def test_created(self):
        with tempfile.TemporaryDirectory() as parent:
            folder = open_dir(f" {parent}/a/b ")
            self.assertTrue(folder.is_dir())

    def test_settings_from_the_environment(self):
        env = {"TABLEAUTEUR_LIBRE_DATA": "/srv/data", "TABLEAUTEUR_LIBRE_PORT": "8100",
               "TABLEAUTEUR_LIBRE_HOST": "0.0.0.0", "TABLEAUTEUR_LIBRE_ALLOWED_HOSTS": "pi.local"}
        with mock.patch.dict("os.environ", env):
            args = parse_args([])
            self.assertEqual((args.data, args.port, args.host, args.allowed_hosts),
                             ("/srv/data", 8100, "0.0.0.0", "pi.local"))
            self.assertEqual(parse_args(["--data", "/other"]).data, "/other")


class HostNames(unittest.TestCase):
    def test_allowed_hosts(self):
        names = allowed_hosts(" RaspberryPi.local, 192.0.2.7 ", "0.0.0.0")
        self.assertLessEqual({"raspberrypi.local", "192.0.2.7", "localhost"}, names)
        self.assertNotIn("0.0.0.0", names)
        self.assertIsNone(allowed_hosts("*", "0.0.0.0"))

    def test_host_header(self):
        for header, name in (("Localhost:8000", "localhost"), ("[::1]:8000", "::1"), (None, ""), ("[", "")):
            self.assertEqual(handler.host_name(header), name)


class ServerCase(unittest.TestCase):
    """A real server on a free port, with a data folder of its own. Nothing here uses the network."""

    def make_handler(self, folder):
        """The handler class for this test: subclasses add what they test."""
        class TestHandler(handler.Handler):
            allowed_hosts = globals()["allowed_hosts"]("raspberrypi.local", "0.0.0.0")
            data = Path(folder)
            counts = SearchCounts(folder)
            history = History(folder)
            sources = SourceOrder(folder)
            settings = Settings(folder)
        return TestHandler

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), self.make_handler(folder.name))
        self.addCleanup(self.httpd.server_close)
        threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.addCleanup(self.httpd.shutdown)
        quiet = contextlib.redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    def ask(self, path, method="GET", **headers):
        conn = http.client.HTTPConnection("127.0.0.1", self.httpd.server_address[1], timeout=5)
        with contextlib.closing(conn):
            conn.request(method, path, headers={name.replace("_", "-"): v for name, v in headers.items()})
            answer = conn.getresponse()
            return answer, answer.read()

    def json(self, path, method="GET"):
        answer, body = self.ask(path, method)
        self.assertEqual(answer.status, 200, (path, body[:200]))
        return json.loads(body)


class Server(ServerCase):
    def test_static_files(self):
        with tempfile.TemporaryDirectory() as web:
            Path(web, "index.html").write_text("<!doctype html><title>t</title>" + "x" * 2000)
            Path(web, "js").mkdir()
            Path(web, "js", "app.js").write_text("export const a = 1;\n" * 100)
            Path(web, "secret.py").write_text("x")
            with mock.patch.object(handler, "WEB_DIR", Path(web)):
                for path, ctype in (("/", "text/html"), ("/js/app.js", "text/javascript")):
                    answer, body = self.ask(path)
                    self.assertEqual(answer.status, 200, path)
                    self.assertTrue(answer.headers["Content-Type"].startswith(ctype), path)
                    self.assertEqual(answer.headers["Cache-Control"], "no-store")
                    zipped, small = self.ask(path, Accept_Encoding="gzip")
                    self.assertEqual(zipped.headers["Content-Encoding"], "gzip")
                    self.assertEqual(gzip.decompress(small), body)
                for path in ("/secret.py", "/../tableauteur_libre/config.py", "/%2e%2e/server.py", "/missing.js"):
                    self.assertEqual(self.ask(path)[0].status, 404, path)

    def test_page_loads_nothing_from_elsewhere(self):
        with tempfile.TemporaryDirectory() as web:
            Path(web, "index.html").write_text("<!doctype html>")
            with mock.patch.object(handler, "WEB_DIR", Path(web)):
                answer, _ = self.ask("/")
        self.assertEqual(answer.status, 200)
        policy = answer.headers["Content-Security-Policy"]
        self.assertIn("default-src 'self'", policy)
        self.assertNotIn("http", policy)
        self.assertNotIn("unsafe", policy)
        self.assertEqual(answer.headers["Referrer-Policy"], "no-referrer")

    def test_page_files_are_relative(self):
        """Every address in the page's files is relative: it works behind a proxy at a sub-path."""
        for path in WEB_DIR.rglob("*"):
            if path.suffix in (".html", ".js", ".css"):
                text = path.read_text(encoding="utf-8")
                for bad in ('src="/', 'href="/', "fetch(\"/", "fetch('/", "fetch(`/", 'url("/', "url(/"):
                    self.assertNotIn(bad, text, path)

    def test_host_check(self):
        for host in ("localhost:8000", "raspberrypi.local", "127.0.0.1"):
            self.assertEqual(self.ask("/history", Host=host)[0].status, 200, host)
        for host in ("example.com", "evil.raspberrypi.local", ""):
            self.assertEqual(self.ask("/history", Host=host)[0].status, 403, host)
            self.assertEqual(self.ask("/history?word=a", "PATCH", Host=host)[0].status, 403, host)

    def test_sources(self):
        self.assertEqual(self.json("/sources"), {})
        chosen = {"syn": {"order": ["WOLF", "Thésaurus"], "off": ["WOLF"]}}
        query = "?" + urllib.parse.urlencode({"panel": "syn", **chosen["syn"]}, doseq=True)
        self.assertEqual(self.json("/sources" + query, "PATCH"), chosen)
        for refused in ("", "?panel=syn", "?order=a", "?panel=syn&order=a&order=a", "?panel=syn&order=a&off=b",
                        "?panel=syn&order=a&off=a", "?panel=syn&order=" + "a" * 51, "?order=a&panel=" + "a" * 51,
                        "?panel=syn" + "".join(f"&order={n}" for n in range(21))):
            self.assertEqual(self.ask("/sources" + refused, "PATCH")[0].status, 400, refused[:40])
        self.ask("/sources?panel=syn&order=a")  # what another site could send changes nothing
        self.assertNotEqual(self.ask("/sources?panel=syn&order=a", "POST")[0].status, 200)
        self.assertEqual(self.json("/sources"), chosen)
        self.assertEqual(SourceOrder(self.folder).all(), chosen)  # still there after a restart

    def test_settings(self):
        self.assertEqual(self.json("/settings"), {"keep_downloads": False})
        self.assertEqual(self.json("/settings?name=keep_downloads&value=1", "PATCH"), {"keep_downloads": True})
        for refused in ("?name=keep_downloads&value=2", "?name=other&value=1", ""):
            self.assertEqual(self.ask("/settings" + refused, "PATCH")[0].status, 400, refused)
        self.ask("/settings?name=keep_downloads&value=0")  # a GET changes nothing
        self.assertNotEqual(self.ask("/settings?name=keep_downloads&value=0", "POST")[0].status, 200)
        self.assertTrue(Settings(self.folder).get("keep_downloads"))

    def count(self, word, method="PATCH"):
        """A search of `word`, as the page sends it."""
        return self.ask("/history?word=" + urllib.parse.quote(word), method)

    def counts(self, path="/counts"):
        answer = self.json(path)
        return list((answer["counts"] if path == "/history" else answer).items())

    def test_counts(self):
        self.assertEqual(self.counts(), [])
        self.assertEqual(json.loads(self.count("maison")[1])["counts"], {"maison": 1})
        for expected in (1, 2):
            answer, body = self.count("s'évanouir")
            self.assertEqual((answer.status, json.loads(body)["counts"]["s'évanouir"]), (200, expected))
        counted = [("s'évanouir", 2), ("maison", 1)]  # the most searched first
        self.assertEqual(self.counts(), counted)
        self.assertEqual(self.counts("/history"), counted)
        answer = self.json("/history", "DELETE")
        self.assertEqual((answer["words"], list(answer["counts"].items())), ([], counted))
        self.assertEqual(self.counts(), counted)
        self.assertEqual(list(SearchCounts(self.folder).all().items()), counted)  # still there after a restart

    def test_counts_refused(self):
        for word in ("", "  ", "a" * (WORD_MAX + 1)):
            self.assertEqual(self.count(word)[0].status, 400, word)
        self.assertEqual(self.ask("/history?word=maison&verb=2", "PATCH")[0].status, 400)
        self.assertEqual(self.ask("/counts?word=maison", "PATCH")[0].status, 404)  # /history counts
        self.count("maison", "GET")  # what another site could send counts nothing
        self.assertNotEqual(self.count("maison", "POST")[0].status, 200)
        self.assertEqual(self.counts(), [])

    def test_counts_at_the_same_time(self):
        with ThreadPoolExecutor(8) as pool:
            answers = list(pool.map(lambda _: self.count("maison")[0].status, range(40)))
        self.assertEqual(set(answers), {200})
        self.assertEqual(self.counts(), [("maison", 40)])
        self.assertEqual(self.json("/history")["words"], [entry("maison")])

    def test_counts_off(self):
        self.httpd.RequestHandlerClass.counts = None
        answer, body = self.count("maison")
        self.assertEqual((answer.status, json.loads(body)), (200, {"words": [entry("maison")], "counts": {}}))
        self.assertEqual(self.counts(), [])

    def test_history(self):
        self.assertEqual(self.json("/history")["words"], [])
        self.count("maison")
        self.count("s'évanouir")
        self.ask("/history?word=maison&verb=0", "PATCH")
        words = [entry("maison", False), entry("s'évanouir")]
        self.assertEqual(self.json("/history")["words"], words)
        self.assertEqual(History(self.folder).all(), words)  # still there after a restart
        self.assertGreater(self.json("/sizes")["history"], 0)
        self.assertEqual(self.json("/history", "DELETE")["words"], [])
        self.assertEqual(self.json("/history")["words"], [])
        self.assertEqual(self.json("/sizes")["history"], 0)

    def test_history_refused(self):
        self.count("maison")
        for query in ("", "?word=", "?word=%20%20", "?word=" + "a" * (WORD_MAX + 1), "?word=maison&verb=2",
                      "?word=maison&verb=true"):
            self.assertEqual(self.ask("/history" + query, "PATCH")[0].status, 400, query[:20])
        self.ask("/history?word=lit")  # what another site could send changes nothing
        self.assertNotEqual(self.ask("/history?word=lit", "POST")[0].status, 200)
        self.assertEqual(self.json("/history")["words"], [entry("maison")])

    def test_sizes(self):
        sizes = self.json("/sizes")
        self.assertGreater(sizes["counts"], 0)
        self.assertGreaterEqual(sizes["total"], sizes["counts"])

    def test_unknown_paths(self):
        for method in ("PATCH", "DELETE"):
            self.assertEqual(self.ask("/nothing", method)[0].status, 404, method)



class ResourceRoutes(ServerCase):
    """GET, PUT, PATCH and DELETE /resources, GET /credits, on a made-up catalog served by a local server."""

    def make_handler(self, folder):
        self.files = FileServer()
        self.addCleanup(self.files.close)
        sha = self.files.add("/words.txt", b"un deux trois")
        catalog = (Resource(
            id="base", name="Base", description="Pour les tests.", panels=("base",), homepage="https://example.invalid/",
            licence=Licence("Libre", "CC0-1.0", "https://example.invalid/l", "Rien."), attribution="Personne",
            files=(File(self.files.url("/words.txt"), 13, sha256=sha),), built=100, minutes=(1, 1), depends=(),
            version="1", changes="Aucun."),)

        def build(ctx):
            path = ctx.fetch(ctx.resource.files[0])
            ctx.db.execute("CREATE TABLE words (word)")
            ctx.insert("INSERT INTO words VALUES (?)", ((w,) for w in path.read_text().split()))

        base = super().make_handler(folder)
        self.manager = Manager(folder, base.settings, catalog=catalog, builders={"base": build}, log=lambda *a: None)
        self.manager.start()
        self.addCleanup(self.manager.stop)

        class TestHandler(base):
            resources = self.manager
        return TestHandler

    def error(self, path, method, status):
        answer, body = self.ask(path, method)
        self.assertEqual(answer.status, status, (path, body))
        return json.loads(body)["error"]

    def test_install_then_delete(self):
        state = self.json("/resources")
        self.assertEqual([r["id"] for r in state["resources"]], ["base"])
        self.assertIsNone(state["resources"][0]["installed"])
        self.assertIn("free", state)
        self.assertEqual(self.json("/resources/estimate?id=base")["ids"], ["base"])
        self.assertEqual(self.ask("/resources?id=base", "GET")[0].status, 200)  # a GET installs nothing
        self.assertTrue(self.manager.wait_idle(1))
        self.assertIsNone(self.json("/resources")["resources"][0]["job"])
        self.json("/resources?id=base", "PUT")
        self.assertTrue(self.manager.wait_idle(10))
        installed = self.json("/resources")["resources"][0]["installed"]
        self.assertEqual(installed["version"], "1")
        credits = self.json("/credits")
        self.assertEqual(credits["app"]["licence"], "AGPL-3.0-or-later")
        self.assertTrue(credits["app"]["source"].startswith("https://"))
        self.assertEqual(credits["resources"][0]["changes"], "Aucun.")
        self.assertGreater(self.json("/sizes")["resources"]["base"], 0)
        self.assertIsNone(self.json("/resources/base", "DELETE")["resources"][0]["installed"])
        self.assertEqual(self.json("/credits")["resources"], [])

    def test_cancel_all(self):
        self.assertEqual(self.ask("/resources?action=cancel", "GET")[0].status, 200)  # a GET cancels nothing
        self.json("/resources?id=base", "PUT")
        state = self.json("/resources?action=cancel", "PATCH")
        self.assertIn("resources", state)
        self.assertTrue(self.manager.wait_idle(10))
        base = self.json("/resources")["resources"][0]
        self.assertIsNone(base["job"])
        self.assertIn("inconnue", self.error("/resources?action=dance", "PATCH", 400))

    def test_refusals(self):
        self.assertIn("inconnue", self.error("/resources?id=nope", "PUT", 400))
        self.assertIn("inconnue", self.error("/resources/nope?action=cancel", "PATCH", 400))
        self.assertIn("inconnue", self.error("/resources/base?action=dance", "PATCH", 400))
        self.assertIn("reprendre", self.error("/resources/base?action=resume", "PATCH", 409))
        self.assertIn("installée", self.error("/resources/base?action=check", "PATCH", 409))
        for method in ("POST",):
            self.assertNotEqual(self.ask("/resources?id=base", method)[0].status, 200)
        self.assertEqual(self.ask("/resources/base/x", "DELETE")[0].status, 404)
        self.assertEqual(self.files.requests, [])  # nothing above went to the network

if __name__ == "__main__":
    unittest.main()
