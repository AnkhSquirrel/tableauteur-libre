"""The Lexique build (resources/build_lexique.py) and the word lookups (lookup/words.py), on a few rows written
for the tests in Lexique's format (made-up frequencies, never an excerpt of the real table)."""
import json
import sqlite3
import sys
import urllib.parse
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tableauteur_libre import lookup  # noqa: E402
from tableauteur_libre.lookup import words  # noqa: E402
from tableauteur_libre.resources import build, build_lexique  # noqa: E402
from tableauteur_libre.resources.catalog import BY_ID  # noqa: E402
from tableauteur_libre.text import clean, ligatures, plain, split_pronoun  # noqa: E402
from test_server import ServerCase  # noqa: E402

COLUMNS = "ortho\tphon\tlemme\tcgram\tgenre\tnombre\tfreqlemfilms2\tfreqlemlivres\tfreqfilms2\tfreqlivres\tinfover"
ROWS = """\
maison\tx\tmaison\tNOM\tf\ts\t0\t0\t300\t500\t
maisons\tx\tmaison\tNOM\tf\tp\t0\t0\t50\t100\t
prit\tx\tprendre\tVER\t\t\t0\t0\t5\t20\tind:pas:3s;
prendre\tx\tprendre\tVER\t\t\t0\t0\t200\t300\tinf;
fermée\tx\tfermé\tADJ\tf\ts\t0\t0\t10\t30\t
fermée\tx\tfermer\tVER\tf\ts\t0\t0\t8\t25\tpar:pas;
été\tx\tété\tNOM\tm\ts\t0\t0\t100\t200\t
été\tx\têtre\tAUX\t\t\t0\t0\t500\t900\tpar:pas;
suis\tx\têtre\tAUX\t\t\t0\t0\t900\t40\tind:pre:1s;
suis\tx\têtre\tVER\t\t\t0\t0\t60\t5\tind:pre:1s;
suis\tx\tsuivre\tVER\t\t\t0\t0\t800\t50\tind:pre:1s;ind:pre:2s;
souriant\tx\tsouriant\tADJ\tm\ts\t0\t0\t2\t10\t
souriant\tx\tsourire\tVER\t\t\t0\t0\t5\t30\tpar:pre;
chuchotant\tx\tchuchoter\tVER\t\t\t0\t0\t1\t8\tpar:pre;
étudiant\tx\tétudiant\tNOM\tm\ts\t0\t0\t30\t40\t
étudiant\tx\tétudier\tVER\t\t\t0\t0\t2\t3\tpar:pre;
lentement\tx\tlentement\tADV\t\t\t0\t0\t20\t60\t
appartement\tx\tappartement\tNOM\tm\ts\t0\t0\t90\t80\t
comment\tx\tcomment\tCON\t\t\t0\t0\t900\t400\t
coeur\tx\tcoeur\tNOM\tm\ts\t0\t0\t200\t300\t
coexister\tx\tcoexister\tVER\t\t\t0\t0\t1\t1\tinf;
enfuit\tx\tenfuir\tVER\t\t\t0\t0\t1\t5\tind:pas:3s;ind:pre:3s;
enfuir\tx\tenfuir\tVER\t\t\t0\t0\t2\t10\tinf;
lever\tx\tlever\tVER\t\t\t0\t0\t20\t30\tinf;
chevaux\tx\tcheval\tNOM\tm\tp\t0\t0\t20\t50\t
cheval\tx\tcheval\tNOM\tm\ts\t0\t0\t80\t100\t
actrice\tx\tacteur\tNOM\tf\ts\t0\t0\t20\t10\t
à_tue-tête\tx\tà_tue-tête\tADV\t\t\t0\t0\t1\t1\t
etc.\tx\tetc.\tADV\t\t\t0\t0\t1\t1\t
"""


class FakeManager:
    def __init__(self, folder):
        self.folder = Path(folder)

    def path(self, rid):
        p = self.folder / f"{rid}.sqlite3"
        return p if p.is_file() else None


def build_lexique_into(folder, text):
    resource = BY_ID["lexique"]

    def fetcher(url, dest, **options):
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_text(text, encoding="utf-8")
        return {"url": url, "etag": None, "last_modified": None, "length": len(text)}

    steps = []
    ctx = build.Context(resource, folder, options={}, cancel=threading.Event(),
                        report=lambda *a: steps.append(a), fetcher=fetcher)
    build.run(resource, build_lexique.build, ctx)
    return steps


class Lexique(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.steps = build_lexique_into(cls.folder.name, COLUMNS + "\n" + ROWS)
        cls.store = lookup.Store(FakeManager(cls.folder.name))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def resolve(self, word):
        return words.resolve(self.store, word)

    def test_meta_and_progress(self):
        meta = build.read_meta(Path(self.folder.name) / "lexique.sqlite3")
        self.assertEqual((meta["version"], meta["licence"], meta["forms"]), ("3.83", "CC BY-SA 4.0", "29"))
        self.assertIn("SQLite", meta["changes"])
        self.assertIn("lexique.org", meta["homepage"])
        fractions = [s[2] for s in self.steps]
        self.assertEqual(fractions, sorted(fractions))
        self.assertEqual(fractions[-1], 1.0)
        self.assertFalse((Path(self.folder.name) / "downloads" / "lexique").exists())

    def test_conjugated_forms_search_their_verb(self):
        prit = self.resolve("Prit")
        self.assertEqual((prit["known"], prit["entry"], prit["verb"]), (True, "prendre", True))
        self.assertEqual(self.resolve("prendre")["entry"], "prendre")
        self.assertEqual(self.resolve("s’enfuit")["entry"], "s'enfuir")
        self.assertEqual(self.resolve("se lever")["entry"], "se lever")
        suis = self.resolve("suis")
        self.assertEqual((suis["entry"], suis["verb"], suis["verbs"]), ("être", True, ["être", "suivre"]))

    def test_words_that_are_also_nouns_or_adjectives(self):
        for word, entry, verbs in (("fermée", "fermé", ["fermer"]), ("été", "été", ["être"]),
                                   ("étudiant", "étudiant", ["étudier"]), ("souriant", "souriant", ["sourire"])):
            answer = self.resolve(word)
            self.assertEqual((answer["entry"], answer["verb"], answer["verbs"]), (entry, False, verbs), word)
        self.assertTrue(self.resolve("souriant")["participle"])
        self.assertFalse(self.resolve("étudiant")["participle"])
        chuchotant = self.resolve("chuchotant")
        self.assertEqual((chuchotant["entry"], chuchotant["verb"], chuchotant["participle"]), ("chuchoter", True, True))

    def test_other_words_stay_as_typed(self):
        actrice = self.resolve("actrice")
        self.assertEqual((actrice["entry"], actrice["verb"], actrice["lemma"]), ("actrice", False, "acteur"))
        self.assertEqual(self.resolve("chevaux")["lemma"], "cheval")
        self.assertTrue(self.resolve("lentement")["adverb"])
        self.assertFalse(self.resolve("appartement")["adverb"])
        self.assertFalse(self.resolve("comment")["adverb"])

    def test_ligatures(self):
        for typed in ("coeur", "cœur"):
            self.assertEqual(self.resolve(typed)["entry"], "cœur", typed)
        self.assertIn("cœur", words.word_list(self.store))
        self.assertIn("\ncoexister\n", words.word_list(self.store))

    def test_unknown_words_get_close_spellings(self):
        for typed, first in (("maisson", "maison"), ("msaison", "maison"), ("maiosn", "maison"), ("chavaux", "chevaux"),
                             ("apartement", "appartement"), ("se leveer", "se lever")):
            answer = self.resolve(typed)
            self.assertFalse(answer["known"], typed)
            self.assertEqual(answer["close"][0], first, typed)
            self.assertEqual(answer["entry"], typed)
        self.assertEqual(self.resolve("zzzzzz")["close"], [])
        with self.assertRaises(lookup.BadRequest):
            self.resolve("  ")

    def test_lists(self):
        text = words.word_list(self.store)
        listed = [line for line in text.splitlines() if not line.startswith("#")]
        self.assertEqual(listed[:4], ["être", "maison", "comment", "prendre"])
        self.assertIn("à tue-tête", listed)
        self.assertNotIn("etc.", listed)
        self.assertIn("CC BY-SA 4.0", text)
        db = sqlite3.connect(Path(self.folder.name) / "lexique.sqlite3")
        self.addCleanup(db.close)
        homonyms = {row[0]: row[1:] for row in db.execute("SELECT form, verbs, base, participle FROM homonyms")}
        self.assertEqual(homonyms["fermée"], ("fermer", "fermé", 0))
        self.assertEqual(homonyms["suis"], ("suivre,être", None, 0))
        self.assertEqual(homonyms["souriant"], ("sourire", "souriant", 1))
        self.assertEqual(homonyms["chuchotant"], ("chuchoter", None, 1))
        self.assertEqual(homonyms["étudiant"], ("étudier", "étudiant", 0))
        adverbs = [form for (form,) in db.execute("SELECT form FROM adverbs")]
        self.assertEqual(adverbs, ["lentement"])

    def test_missing(self):
        empty = lookup.Store(FakeManager(Path(self.folder.name) / "nothing"))
        with self.assertRaises(lookup.Missing) as caught:
            words.resolve(empty, "maison")
        self.assertEqual(caught.exception.rid, "lexique")



class Routes(ServerCase):
    """GET /api/resolve and /api/lists/…, through the server."""

    def make_handler(self, folder):
        resources = Path(folder) / "resources"
        resources.mkdir()
        self.manager = FakeManager(resources)
        base = super().make_handler(folder)
        manager = self.manager

        class TestHandler(base):
            pass
        TestHandler.resources = manager
        return TestHandler

    def test_without_lexique(self):
        answer, body = self.ask("/api/resolve?w=maison")
        self.assertEqual(answer.status, 503)
        self.assertEqual(json.loads(body)["missing"], "lexique")
        self.assertEqual(self.ask("/api/lists/words")[0].status, 503)

    def test_with_lexique(self):
        build_lexique_into(self.manager.folder, COLUMNS + "\n" + ROWS)
        self.assertEqual(self.json("/api/resolve?w=prit")["entry"], "prendre")
        self.assertEqual(self.json("/api/resolve?w=" + urllib.parse.quote("cœur"))["entry"], "cœur")
        answer, body = self.ask("/api/lists/words", Accept_Encoding="gzip")
        self.assertEqual(answer.status, 200)
        self.assertTrue(answer.headers["Content-Type"].startswith("text/plain"))
        self.assertEqual(self.ask("/api/resolve?w=")[0].status, 400)
        self.assertEqual(self.ask("/api/nothing")[0].status, 404)
        self.assertEqual(self.ask("/api/lists/nothing")[0].status, 404)
        self.assertEqual(self.ask("/api/resolve?w=prit", "PUT")[0].status, 404)

class Helpers(unittest.TestCase):
    def test_distance(self):
        for a, b, d in (("maison", "maison", 0), ("maisson", "maison", 1), ("maiosn", "maison", 1),
                        ("mason", "maison", 1), ("maizon", "maison", 1), ("mzisoon", "maison", 2),
                        ("abc", "xyz", 3), ("a", "abcd", 3)):
            self.assertEqual(words.distance(a, b), d, (a, b))

    def test_probes(self):
        self.assertEqual(len(words.probes("abcdefghij")), 1 + 7 + 21)
        self.assertIn("maison", words.probes("maisson"))
        self.assertEqual(build_lexique.deletes("ab"), {"ab", "a", "b"})

    def test_text(self):
        self.assertEqual(ligatures("soeurs coexister"), "sœurs coexister")
        self.assertEqual(plain("Cœur’s"), "Coeur's")
        self.assertEqual(clean("  Se   Lever’ "), "se lever'")
        self.assertEqual(split_pronoun("s'enfuir"), ("s'", "enfuir"))
        self.assertEqual(split_pronoun("sel"), ("", "sel"))


if __name__ == "__main__":
    unittest.main()
