"""The Tatoeba build (resources/build_tatoeba.py) and its search in Exemples (lookup/quotes.py), on files written
for the tests in the format of Tatoeba's exports: made-up members and sentences, never an excerpt of the real
exports."""
import bz2
import io
import json
import sqlite3
import sys
import tarfile
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tableauteur_libre import lookup  # noqa: E402
from tableauteur_libre.lookup import quotes  # noqa: E402
from tableauteur_libre.resources import build, build_tatoeba  # noqa: E402
from tableauteur_libre.resources.catalog import BY_ID  # noqa: E402
from test_lexique import FakeManager  # noqa: E402
from test_server import ServerCase  # noqa: E402

LAST_MODIFIED = "Sat, 19 Dec 2026 06:33:54 GMT"
LANGUAGES = "\n".join([
    "fra\t5\tAlice\t", "fra\t3\tBruno\tJ'apprends", "eng\t5\tCarla\t", "fra\t5\tDany\tLangue maternelle",
    "fra\t\\N\tEmma\t", "\t0\tFred\t", "deu\t5\tBruno\t",
]) + "\n"
SENTENCES = "\n".join([
    "1\tfra\tLa maison est grande.\tAlice\t2010-01-01 10:00:00\t\\N",
    "2\tfra\tJe vais à la maison.\tBruno\t2011-01-01 10:00:00\t\\N",  # not a native speaker
    "3\tfra\tUne phrase sans membre sur la maison.\t\\N\t\\N\t\\N",  # no one to credit
    "4\tfra\tElle rentra à la maison après une longue journée passée à marcher dans les collines.\tDany\t\\N\t\\N",
    "5\tfra\tIl prit le dernier train.\tAlice\t\\N\t\\N",
    "6\tfra\t   \tAlice\t\\N\t\\N",
    "x\tfra\tUn identifiant invalide pour la maison.\tAlice\t\\N\t\\N",
    "7\tfra\tLa maison du garde, au bout du chemin, était vide depuis l'hiver.\tDany\t\\N\t\\N",
    "8\tfra\tUne maison traduite d'une autre phrase.\tAlice\t\\N\t\\N",  # a translation
    "9\tfra\tUne maison dont on ignore l'origine.\tDany\t\\N\t\\N",  # its origin unknown
]) + "\n"
# The origin of each sentence: 0 if written as it is, the id of the sentence it translates, or \N.
BASE = "\n".join(["1\t0", "2\t0", "3\t0", "4\t0", "5\t0", "7\t0", "8\t123", "9\t\\N", "x\t0"]) + "\n"


def languages_archive(text=LANGUAGES, name="user_languages.csv"):
    out = io.BytesIO()
    data = text.encode("utf-8")
    with tarfile.open(fileobj=out, mode="w:bz2") as archive:
        info = tarfile.TarInfo(name)
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
    return out.getvalue()


def build_tatoeba_into(folder, sentences=None, languages=None, base=None):
    resource = BY_ID["tatoeba"]
    files = {resource.files[0].url: sentences if sentences is not None else bz2.compress(SENTENCES.encode("utf-8")),
             resource.files[1].url: languages if languages is not None else languages_archive(),
             resource.files[2].url: base if base is not None else bz2.compress(BASE.encode("utf-8"))}

    def fetcher(url, dest, **options):
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(files[url])
        return {"url": url, "etag": '"v1"', "last_modified": LAST_MODIFIED, "length": len(files[url])}

    ctx = build.Context(resource, folder, options={}, cancel=threading.Event(), report=lambda *a: None,
                        fetcher=fetcher)
    build.run(resource, build_tatoeba.build, ctx)


class Tatoeba(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        build_tatoeba_into(cls.folder.name)
        cls.store = lookup.Store(FakeManager(cls.folder.name))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_only_the_sentences_of_native_speakers_first_written_in_french(self):
        meta = build.read_meta(Path(self.folder.name) / "tatoeba.sqlite3")
        self.assertEqual((meta["sentences"], meta["translated"], meta["members"], meta["version"], meta["format"]),
                         ("4", "2", "2", "2026-12-19", "2"))
        self.assertEqual(meta["licence_spdx"], "LicenseRef-CC-BY-2.0-FR")
        db = sqlite3.connect(Path(self.folder.name) / "tatoeba.sqlite3")
        try:
            rows = db.execute("SELECT id, user, length FROM info ORDER BY id").fetchall()
        finally:
            db.close()
        self.assertEqual([(i, u) for i, u, _ in rows], [(1, "Alice"), (4, "Dany"), (5, "Alice"), (7, "Dany")])
        self.assertEqual(rows[0][2], len("La maison est grande."))

    def test_search(self):
        answer = quotes.tatoeba(self.store, "maison", ["maison"])
        texts = [e["text"] for e in answer["excerpts"]]
        self.assertEqual(sorted(texts), sorted([
            "La maison est grande.",
            "Elle rentra à la maison après une longue journée passée à marcher dans les collines.",
            "La maison du garde, au bout du chemin, était vide depuis l'hiver."]))
        self.assertEqual(texts[-1], "La maison est grande.")  # the shortest last: the others say more
        first = answer["excerpts"][0]
        self.assertIn(first["user"], ("Alice", "Dany"))
        self.assertTrue(first["url"].startswith("https://tatoeba.org/fr/sentences/show/"))
        self.assertEqual([first["text"][a:b] for a, b in first["marks"]], ["maison"])
        self.assertEqual(texts, [e["text"] for e in quotes.tatoeba(self.store, "maison", ["maison"])["excerpts"]])
        prit = quotes.tatoeba_query(self.store, {"w": ["prendre"], "f": ["prit|prirent"]})
        self.assertEqual([e["text"] for e in prit["excerpts"]], ["Il prit le dernier train."])
        for left_out in ("vais", "traduite", "origine"):
            with self.subTest(word=left_out), self.assertRaises(lookup.NotFound):
                quotes.tatoeba(self.store, left_out, [left_out])


class Damaged(unittest.TestCase):
    def test_bad_files_keep_no_database(self):
        cases = [
            {"sentences": bz2.compress(SENTENCES.encode("utf-8"))[:40]},
            {"languages": b"not an archive"},
            {"languages": languages_archive(name="other.csv")},
            {"languages": languages_archive("eng\t5\tCarla\t\n")},
            {"sentences": bz2.compress(b"1\teng\tThe house.\tAlice\t\\N\t\\N\n")},
            {"base": bz2.compress(BASE.encode("utf-8"))[:40]},
            {"base": bz2.compress(b"1\t123\n4\t\\N\n")},
        ]
        for case in cases:
            with tempfile.TemporaryDirectory() as folder, self.subTest(case=list(case)):
                with self.assertRaises(build.BuildError):
                    build_tatoeba_into(folder, **case)
                self.assertFalse((Path(folder) / "tatoeba.sqlite3").exists())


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

    def test_tatoeba_route(self):
        answer, body = self.ask("/api/tatoeba?w=maison")
        self.assertEqual((answer.status, json.loads(body)["missing"]), (503, "tatoeba"))
        build_tatoeba_into(self.manager.folder)
        self.assertEqual(self.json("/api/tatoeba?w=maison")["total"], 3)
        self.assertEqual(self.ask("/api/tatoeba?w=inconnu")[0].status, 404)
        self.assertEqual(self.ask("/api/tatoeba?w=")[0].status, 400)


if __name__ == "__main__":
    unittest.main()
