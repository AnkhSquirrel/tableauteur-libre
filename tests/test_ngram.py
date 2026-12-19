"""The Google Books Ngram build (1-grams streamed file by file, capitals merged, tagged n-grams and words outside
Lexique left out, a resumed job not downloading a file read before) and Usage (lookup/usage.py). On files written
for the tests in the 1-grams' format, with made-up counts."""
import gzip
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tableauteur_libre import lookup  # noqa: E402
from tableauteur_libre.lookup import usage  # noqa: E402
from tableauteur_libre.resources import build, build_ngram as ng  # noqa: E402
from tableauteur_libre.resources.catalog import BY_ID  # noqa: E402
from tableauteur_libre.resources.download import DownloadError  # noqa: E402
from test_lexique import COLUMNS, ROWS, FakeManager, build_lexique_into  # noqa: E402
from test_server import ServerCase  # noqa: E402

RESOURCE = BY_ID["ngram"]
TOTALS = "\t" + "\t".join(f"{y},{1000 if y < 1900 else 2000},10,1" for y in range(1790, 2021)) + "\n"


def gz(lines):
    return gzip.compress(("\n".join(lines) + "\n").encode("utf-8"))


FILES = [
    gz(["maison\t1800,10,1\t1801,20,2\t1950,40,3\t2019,100,9", "maison_NOUN\t1800,999,1",
        "zzzz\t1800,5,1", "lever\t1799,7,1\t1800,2,1"]),
    gz(["Maison\t1800,5,1\t2019,50,9\t2020,999,9", "MAISON\t1801,1,1"]),
    gz(["cheval\t1900,8,1"]),
    gz([]), gz([]), gz([]),
]


def fetcher_for(files, missing=(), log=None):
    names = [f.name for f in RESOURCE.files]

    def fetcher(url, dest, **options):
        name = url.rsplit("/", 1)[1]
        if log is not None:
            log.append(name)
        if name == names[0]:
            data = TOTALS.encode("ascii")
        else:
            i = names.index(name) - 1
            if i in missing:
                raise DownloadError(f"HTTP 503 : {url}")
            data = files[i]
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(data)
        return {"url": url, "etag": None, "last_modified": None, "length": len(data)}
    return fetcher


def build_ngram_into(folder, files=FILES, missing=(), log=None, fresh=False):
    ctx = build.Context(RESOURCE, folder, options={}, cancel=threading.Event(), report=lambda *a: None,
                        fetcher=fetcher_for(files, missing, log), fresh=fresh)
    build.run(RESOURCE, ng.build, ctx)


class Build(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        build_lexique_into(self.folder.name, COLUMNS + "\n" + ROWS)

    def counts(self):
        db = build.open_ro(Path(self.folder.name) / "ngram.sqlite3")
        try:
            return {k: list(ng.unpack(v)) for k, v in db.execute("SELECT key, data FROM counts")}, \
                dict(db.execute("SELECT year, words FROM totals"))
        finally:
            db.close()

    def test_build(self):
        build_ngram_into(self.folder.name)
        counts, totals = self.counts()
        self.assertEqual(sorted(counts), ["cheval", "lever", "maison"])
        maison = counts["maison"]
        self.assertEqual(len(maison), ng.YEARS)
        # "maison", "Maison" and "MAISON" merged across files; "maison_NOUN" and 2020 left out.
        self.assertEqual((maison[0], maison[1], maison[150], maison[-1]), (15, 21, 40, 150))
        self.assertEqual(counts["lever"][0], 2)  # 1799 is before START
        self.assertEqual((totals[1800], totals[2019], len(totals)), (1000, 2000, ng.YEARS))
        downloads = Path(self.folder.name) / "downloads" / "ngram"
        self.assertFalse(downloads.exists())  # read and deleted

    def test_resume_skips_files_read(self):
        with self.assertRaises(DownloadError):
            build_ngram_into(self.folder.name, missing={1})
        downloads = Path(self.folder.name) / "downloads" / "ngram"
        first = RESOURCE.files[1].name
        self.assertTrue((downloads / (first + ".counts.gz")).exists())
        self.assertFalse((downloads / first).exists())  # deleted once read
        log = []
        build_ngram_into(self.folder.name, log=log)
        self.assertNotIn(first, log)
        self.assertEqual(self.counts()[0]["maison"][0], 15)
        # A new install starts afresh.
        log = []
        with self.assertRaises(DownloadError):
            build_ngram_into(self.folder.name, missing={2}, log=log)
        build_ngram_into(self.folder.name, log=log, fresh=True)
        self.assertIn(first, log)

    def test_damaged(self):
        with self.assertRaises(build.BuildError):
            build_ngram_into(self.folder.name, files=[b"not gzip"] + FILES[1:])
        self.assertFalse((Path(self.folder.name) / "ngram.sqlite3").exists())
        with self.assertRaises(build.BuildError):
            build_ngram_into(self.folder.name, files=[gz(["zzzz\t1800,1,1"])] + [gz([])] * 5)


class Usage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        build_lexique_into(cls.folder.name, COLUMNS + "\n" + ROWS)
        build_ngram_into(cls.folder.name)
        cls.store = lookup.Store(FakeManager(cls.folder.name))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def ask(self, word, synonyms=""):
        return usage.usage_query(self.store, {"w": [word], "s": [synonyms]})

    def test_series(self):
        answer = self.ask("maison", "cheval|inconnu|maison")
        self.assertEqual((answer["start"], answer["end"], answer["smoothing"]), (1800, 2019, 3))
        words = [s["word"] for s in answer["series"]]
        self.assertEqual(words, ["maison", "cheval", "inconnu"])
        maison, cheval, unknown = (s["values"] for s in answer["series"])
        self.assertIsNone(unknown)
        # 1800: (15 + 21) / 1000 over the four years 1800-1803 that exist.
        self.assertAlmostEqual(maison[0], (0.015 + 0.021) / 4)
        self.assertAlmostEqual(maison[-1], (150 / 2000) / 4)
        self.assertAlmostEqual(sum(cheval), 0.004)  # 8 / 2000, spread over seven years

    def test_words(self):
        self.assertEqual(self.ask("se lever")["series"][0]["word"], "lever")
        with self.assertRaises(lookup.NotFound):
            self.ask("inconnu")
        with self.assertRaises(lookup.BadRequest):
            self.ask("")


class Routes(ServerCase):
    def make_handler(self, folder):
        resources = Path(folder) / "resources"
        resources.mkdir()
        self.manager = FakeManager(resources)
        base = super().make_handler(folder)

        class TestHandler(base):
            pass
        TestHandler.resources = self.manager
        return TestHandler

    def test_usage_route(self):
        answer, body = self.ask("/api/usage?w=maison")
        self.assertEqual((answer.status, json.loads(body)["missing"]), (503, "ngram"))
        build_lexique_into(self.manager.folder, COLUMNS + "\n" + ROWS)
        build_ngram_into(self.manager.folder)
        self.assertEqual(len(self.json("/api/usage?w=maison&s=cheval")["series"]), 2)
        self.assertEqual(self.ask("/api/usage?w=inconnu")[0].status, 404)


if __name__ == "__main__":
    unittest.main()
