"""The resource manager (resources/jobs.py) and the build framework (resources/build.py), on a made-up catalog
whose files a local server (fileserver.py) serves: never the network."""
import dataclasses
import json
import sys
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fileserver import FileServer  # noqa: E402

from tableauteur_libre.resources.build import BuildError, read_meta  # noqa: E402
from tableauteur_libre.resources.catalog import CATALOG, Choice, File, Licence, Option, Resource  # noqa: E402
from tableauteur_libre.resources.jobs import Manager, NoSpace, Refused, Unknown  # noqa: E402
from tableauteur_libre.settings import Settings  # noqa: E402

LICENCE = Licence("Libre", "CC0-1.0", "https://example.invalid/licence")
WORDS = "maison chat chien arbre\n".encode("utf-8") * 50  # made up for the tests


def resource(rid, files, depends=("base",), **more):
    return Resource(id=rid, name=f"Ressource {rid}", description="", panels=("def",), homepage="https://example.invalid/",
                    licence=LICENCE, attribution="Personne", files=files, built=1000, minutes=(1, 1), depends=depends,
                    **more)


def build_words(ctx):
    """Reads its first file, one word per space: a table `words`."""
    path = ctx.fetch(ctx.resource.files[0], span=(0, 0.5))
    ctx.db.execute("CREATE TABLE words (word TEXT)")
    ctx.progress(0.6, "Mots")
    ctx.insert("INSERT INTO words VALUES (?)", ((w,) for w in path.read_text(encoding="utf-8").split()), batch=7)
    return {"version": "v-" + str(len(ctx.options))}


def build_broken(ctx):
    ctx.fetch(ctx.resource.files[0])
    ctx.db.execute("CREATE TABLE half (x)")
    raise BuildError("données inattendues")


class Catalog(unittest.TestCase):
    def test_one_recommended_resource_per_category(self):
        recommended = [r.panels[0] for r in CATALOG if r.recommended]
        self.assertEqual(len(recommended), len(set(recommended)), recommended)


class Jobs(unittest.TestCase):
    def setUp(self):
        self.server = FileServer()
        self.addCleanup(self.server.close)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        sha = self.server.add("/words.txt", WORDS)
        self.server.add("/extra.txt", b"un deux trois")
        self.server.add("/bad.txt", b"abc")
        self.started = threading.Event()
        self.catalog = (
            resource("base", (File(self.server.url("/words.txt"), len(WORDS), sha256=sha),), depends=(), version="1"),
            resource("extra", (File(self.server.url("/extra.txt"), 13),),
                     options=(Option("set", "Livres", "a", (Choice("a", "A"), Choice("b", "B"))),
                              Option("max_books", "Max", 0))),
            resource("bad", (File(self.server.url("/bad.txt"), 3, sha256="0" * 64),)),
            resource("slow", (File(self.server.url("/extra.txt"), 13),)),
        )
        self.builders = {"base": build_words, "extra": build_words, "bad": build_words, "slow": self.build_slow}
        self.settings = Settings(self.data)
        self.manager = self.make_manager()

    def make_manager(self, **more):
        m = Manager(self.data, self.settings, catalog=self.catalog, builders=self.builders,
                    fetch_options={"backoff": 0.01}, log=lambda *a: None, **more)
        m.start()
        self.addCleanup(m.stop)
        return m

    def build_slow(self, ctx):
        ctx.fetch(ctx.resource.files[0])
        ctx.progress(0.5, "Lent")
        self.started.set()
        while True:
            ctx.check()
            time.sleep(0.01)

    def install(self, *ids, **options):
        queued = self.manager.install(list(ids), options)
        self.assertTrue(self.manager.wait_idle(20))
        return queued

    def job(self, rid):
        return next(r for r in self.manager.snapshot()["resources"] if r["id"] == rid)["job"]

    def words(self, rid):
        db = sqlite3.connect(self.data / "resources" / f"{rid}.sqlite3")
        try:
            return [w for (w,) in db.execute("SELECT word FROM words")]
        finally:
            db.close()

    def test_installs_its_dependencies_first(self):
        self.assertEqual(self.install("extra"), ["base", "extra"])
        self.assertEqual(len(self.words("base")), 200)
        self.assertEqual(self.words("extra"), ["un", "deux", "trois"])
        meta = read_meta(self.data / "resources" / "base.sqlite3")
        self.assertEqual((meta["id"], meta["version"], meta["licence"]), ("base", "v-0", "Libre"))
        self.assertIn("words.txt", json.loads(meta["files"]))
        self.assertFalse((self.data / "resources" / "downloads" / "base").exists())  # deleted once built
        self.assertFalse(list((self.data / "resources").glob("*.tmp")))
        snap = self.manager.snapshot()
        self.assertFalse(snap["busy"])
        base = snap["resources"][0]
        self.assertEqual(base["installed"]["version"], "v-0")
        self.assertIsNone(base["job"])
        self.assertEqual(json.loads((self.data / "resources" / "state.json").read_text())["jobs"], {})

    def test_options_and_an_installed_resource(self):
        self.install("extra", extra={"set": "b"})
        info = self.manager.snapshot()["resources"][1]["installed"]
        self.assertEqual(info["options"], {"set": "b", "max_books": 0})
        self.assertEqual(self.manager.install(["extra"], {"extra": {"set": "b"}}), [])  # already so
        self.assertEqual(self.install("extra", extra={"set": "a"}), ["extra"])  # other options: built again
        with self.assertRaises(Unknown):
            self.manager.install(["extra"], {"extra": {"set": "c"}})
        with self.assertRaises(Unknown):
            self.manager.install(["extra"], {"extra": {"max_books": "-1"}})
        with self.assertRaises(Unknown):
            self.manager.install(["nope"])

    def test_a_resource_without_builder_is_not_available(self):
        del self.builders["extra"]
        resources = {r["id"]: r for r in self.manager.snapshot()["resources"]}
        self.assertEqual((resources["base"]["available"], resources["extra"]["available"]), (True, False))
        with self.assertRaises(Refused):
            self.manager.install(["extra"])
        self.assertFalse(self.manager.snapshot()["busy"])

    def test_keeps_the_downloads_if_asked(self):
        self.settings.set("keep_downloads", True)
        self.install("base")
        self.assertTrue((self.data / "resources" / "downloads" / "base" / "words.txt").exists())
        self.assertGreater(self.manager.sizes()["downloads"], 0)
        self.install("base")  # nothing to do: already installed
        self.manager.action("base", "update")
        self.assertTrue(self.manager.wait_idle(20))
        self.assertEqual(len(self.server.gets("/words.txt")), 1)  # the kept file, checked, was used again

    def test_a_failed_build_keeps_the_old_database(self):
        self.install("base")
        self.builders["base"] = build_broken
        self.manager.action("base", "update")
        self.assertTrue(self.manager.wait_idle(20))
        job = self.job("base")
        self.assertEqual(job["status"], "error")
        self.assertIn("données inattendues", job["message"].lower())
        self.assertEqual(len(self.words("base")), 200)  # still the old one
        self.assertFalse(list((self.data / "resources").glob("*.tmp")))

    def test_a_wrong_checksum_is_an_error(self):
        self.install("base")
        self.install("bad")
        job = self.job("bad")
        self.assertEqual(job["status"], "error")
        self.assertIn("somme de contrôle", job["message"].lower())
        self.assertFalse((self.data / "resources" / "bad.sqlite3").exists())
        self.manager.action("bad", "cancel")  # gives it up
        self.assertIsNone(self.job("bad"))

    def test_a_restart_shows_interrupted_then_resumes(self):
        self.manager.stop()
        (self.data / "resources" / "state.json").write_text(json.dumps(
            {"jobs": {"base": {"status": "downloading", "options": {}}, "extra": {"status": "queued", "options": {}}}}))
        self.manager = self.make_manager()
        self.assertEqual(self.job("base")["status"], "interrupted")
        self.assertEqual(self.job("extra")["status"], "interrupted")
        self.assertFalse(self.manager.snapshot()["busy"])
        self.manager.action("base", "resume")
        self.manager.action("extra", "resume")
        self.assertTrue(self.manager.wait_idle(20))
        self.assertIsNone(self.job("extra"))
        self.assertEqual(self.words("extra"), ["un", "deux", "trois"])

    def test_a_database_of_an_older_format_is_outdated(self):
        self.install("base")
        installed = lambda: self.manager.snapshot()["resources"][0]["installed"]  # noqa: E731
        self.assertFalse(installed()["outdated"])
        self.assertEqual(read_meta(self.data / "resources" / "base.sqlite3")["format"], "1")
        self.manager.stop()
        self.catalog = (dataclasses.replace(self.catalog[0], format=2),) + self.catalog[1:]
        self.manager = self.make_manager()
        self.assertTrue(installed()["outdated"])
        self.manager.action("base", "update")
        self.assertTrue(self.manager.wait_idle(20))
        self.assertFalse(installed()["outdated"])

    def test_cancel(self):
        self.install("base")
        self.manager.install(["slow"])
        self.assertTrue(self.started.wait(10))
        self.assertEqual(self.job("slow")["status"], "building")
        self.assertTrue(self.manager.snapshot()["busy"])
        self.manager.action("slow", "cancel")
        self.assertTrue(self.manager.wait_idle(10))
        self.assertEqual(self.job("slow")["status"], "cancelled")
        self.assertFalse((self.data / "resources" / "slow.sqlite3").exists())
        with self.assertRaises(Refused):
            self.manager.action("base", "resume")

    def test_cancel_before_it_starts(self):
        self.install("base")
        self.manager.install(["slow"])
        self.assertTrue(self.started.wait(10))
        self.manager.install(["extra"])
        self.manager.action("extra", "cancel")
        self.assertEqual(self.job("extra")["status"], "cancelled")
        self.manager.action("slow", "cancel")
        self.assertTrue(self.manager.wait_idle(10))
        self.assertFalse((self.data / "resources" / "extra.sqlite3").exists())

    def test_cancel_all(self):
        self.install("base")
        self.install("bad")  # an error: stopped, what it downloaded still there
        self.assertEqual(self.job("bad")["status"], "error")
        self.manager.install(["slow"])
        self.assertTrue(self.started.wait(10))
        self.manager.install(["extra"])  # waits behind it
        self.assertEqual(self.job("extra")["status"], "queued")
        self.manager.cancel_all()
        self.assertTrue(self.manager.wait_idle(10))
        snap = self.manager.snapshot()
        self.assertEqual([r["id"] for r in snap["resources"] if r["job"]], [])
        self.assertFalse(snap["busy"])
        self.assertIsNotNone(snap["resources"][0]["installed"])  # what is installed stays
        for rid in ("slow", "extra", "bad"):
            self.assertFalse((self.data / "resources" / f"{rid}.sqlite3").exists(), rid)
            self.assertFalse((self.data / "resources" / "downloads" / rid).exists(), rid)
        self.assertEqual(json.loads((self.data / "resources" / "state.json").read_text())["jobs"], {})
        self.manager.cancel_all()  # nothing left: nothing to do
        self.assertEqual(self.install("extra"), ["extra"])  # and a new installation runs as before

    def test_giving_up_deletes_what_a_stopped_build_left(self):
        """A build cut off by a stop of the server leaves its database half written: cancelling the job deletes it,
        and so does "Tout annuler"."""
        self.install("base")
        self.manager.stop()
        resources = self.data / "resources"
        for rid in ("extra", "slow"):
            for suffix in (".sqlite3.tmp", ".sqlite3.tmp-journal"):
                (resources / (rid + suffix)).write_bytes(b"half written")
        (resources / "state.json").write_text(json.dumps(
            {"jobs": {"extra": {"status": "building", "options": {}}, "slow": {"status": "downloading", "options": {}}}}))
        self.manager = self.make_manager()
        self.assertEqual(self.job("extra")["status"], "interrupted")
        self.assertTrue((resources / "extra.sqlite3.tmp").exists())  # until the job is resumed or given up
        self.manager.action("extra", "cancel")
        self.assertIsNone(self.job("extra"))
        self.assertFalse((resources / "extra.sqlite3.tmp").exists())
        self.assertTrue((resources / "slow.sqlite3.tmp").exists())
        self.manager.cancel_all()
        self.assertEqual(sorted(p.name for p in resources.iterdir() if p.is_file()), ["base.sqlite3", "state.json"])

    def test_delete(self):
        self.install("extra")
        with self.assertRaisesRegex(Refused, "Ressource extra en dépend"):
            self.manager.remove("base")
        self.manager.remove("extra")
        self.manager.remove("base")
        self.assertEqual(list((self.data / "resources").glob("*.sqlite3")), [])
        self.assertIsNone(self.manager.snapshot()["resources"][0]["installed"])

    def test_refuses_without_free_space(self):
        self.manager.stop()
        self.manager = self.make_manager(disk_usage=lambda path: SimpleNamespace(free=10))
        with self.assertRaisesRegex(NoSpace, "espace libre"):
            self.manager.install(["extra"])
        self.assertEqual(self.manager.queue, [])
        self.assertEqual(self.manager.jobs, {})
        estimate = self.manager.estimate(["extra"])
        self.assertEqual(estimate["ids"], ["base", "extra"])
        self.assertEqual(list(estimate["downloads"]), ["base", "extra"])
        self.assertEqual(sum(estimate["downloads"].values()), estimate["download"])
        self.assertFalse(estimate["enough"])

    def test_check_for_updates(self):
        self.install("extra")
        calls = []

        def header(url):
            calls.append(url)
            return {"etag": '"autre"', "last_modified": None, "length": 13}
        self.manager.header = header
        self.assertTrue(self.manager.check("extra")["available"])  # its file changes upstream
        self.manager.header = lambda url: {"etag": None, "last_modified": None, "length": 13}
        self.assertFalse(self.manager.check("extra")["available"])
        with self.assertRaises(Refused):
            self.manager.check("slow")  # not installed
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
