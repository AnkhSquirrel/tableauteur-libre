"""Autour du mot (lookup/around.py): the log-likelihood, the words near a word in the books, the Wiktionnaire's
derived and related words and etymology. On a Lexique, books and entries written for the tests."""
import gzip
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tableauteur_libre import lookup  # noqa: E402
from tableauteur_libre.lookup import around  # noqa: E402
from test_gutenberg import FOOTER, HEADER, build_gutenberg_into, catalog_csv, row  # noqa: E402
from test_lexique import COLUMNS, ROWS, FakeManager, build_lexique_into  # noqa: E402
from test_server import ServerCase  # noqa: E402
from test_wiktionnaire import build_wiktionnaire_into, dump, fr  # noqa: E402

MORE_ROWS = """\
toit\tx\ttoit\tNOM\tm\ts\t0\t0\t50\t60\t
toits\tx\ttoit\tNOM\tm\tp\t0\t0\t10\t20\t
rouge\tx\trouge\tADJ\tm\ts\t0\t0\t50\t60\t
porte\tx\tporte\tNOM\tf\ts\t0\t0\t80\t90\t
était\tx\têtre\tAUX\t\t\t0\t0\t900\t900\tind:imp:3s;
avait\tx\tavoir\tAUX\t\t\t0\t0\t900\t900\tind:imp:3s;
la\tx\tla\tART:def\tf\ts\t0\t0\t900\t900\t
"""

# "toit" comes near "maison" every time, and seldom elsewhere; "porte" as often near it, but everywhere else too.
BOOK = HEADER + "\n\n".join(
    [f"La maison avait un toit {c} et une porte étroite, au bout du chemin." for c in ("rouge", "gris", "bas", "neuf")]
    + ["Les toits de la maison était rouges sous le soleil couchant de l'été."]
    + [f"Une porte s'ouvrit dans le mur, puis une autre porte, et encore une porte {n}." for n in range(12)]
    + ["Il prit la route avant l'aube, sans rien emporter que son bâton."]
) + FOOTER


class G2(unittest.TestCase):
    def test_values(self):
        self.assertAlmostEqual(around.g2(25, 25, 25, 25), 0.0)
        self.assertAlmostEqual(around.g2(10, 0, 0, 10), 40 * math.log(2))
        self.assertGreater(around.g2(20, 80, 100, 9800), around.g2(5, 95, 100, 9800))


class Around(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        folder = cls.folder.name
        build_lexique_into(folder, COLUMNS + "\n" + ROWS + MORE_ROWS)
        catalog = catalog_csv([row(10, "Le Roman du toit", "Durand, Paul, 1800-1870", "Fiction")])
        build_gutenberg_into(folder, files={"catalog": catalog, 10: BOOK.encode("utf-8")})
        cls.store = lookup.Store(FakeManager(folder))
        entries = [fr("maison", "noun", "Nom commun", [{"glosses": ["Sens inventé."]}],
                      etymology_texts=["Du latin inventé mansio."],
                      derived=[{"word": "maisonnée"}, {"word": "à la maison"}],
                      related=[{"word": "⌂"}, {"word": "maisonnette"}]),
                   fr("maison", "adj", "Adjectif", [{"glosses": ["Fait sur place."]}],
                      etymology_texts=["Du latin inventé mansio."], derived=[{"word": "maisonnée"}])]
        cls.wikt = tempfile.TemporaryDirectory()
        build_lexique_into(cls.wikt.name, COLUMNS + "\n" + ROWS + MORE_ROWS)
        build_wiktionnaire_into(cls.wikt.name, gzip.compress(dump(entries)))
        cls.both = Path(cls.wikt.name)
        (cls.both / "gutenberg.sqlite3").write_bytes((Path(folder) / "gutenberg.sqlite3").read_bytes())
        cls.store_both = lookup.Store(FakeManager(cls.both))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()
        cls.wikt.cleanup()

    def ask(self, word, source, lemma="", store=None):
        return around.around_query(store or self.store, {"w": [word], "source": [source], "lemma": [lemma]})

    def test_associated(self):
        answer = self.ask("maison", "gutenberg")
        words = [w["word"] for w in answer["words"]]
        self.assertEqual(words[0], "toit")  # "toits" counts for it
        self.assertEqual(answer["words"][0]["count"], 5)
        self.assertNotIn("porte", words)  # as frequent elsewhere: not more often near "maison"
        self.assertNotIn("être", words)
        self.assertNotIn("la", words)
        self.assertEqual((answer["books"], answer["occurrences"]), (1, 5))
        self.assertEqual(answer["etymology"], [])  # no Wiktionnaire installed
        self.assertEqual(self.ask("maisons", "gutenberg", lemma="maison")["words"][0]["word"], "toit")
        with self.assertRaises(lookup.NotFound):
            self.ask("cheval", "gutenberg")

    def test_wiktionnaire(self):
        answer = self.ask("maison", "wiktionnaire", store=self.store_both)
        self.assertEqual((answer["derived"], answer["related"]), (["maisonnée", "à la maison"], ["maisonnette"]))
        self.assertEqual(answer["etymology"], [{"title": "Nom commun", "text": "Du latin inventé mansio."}])
        self.assertNotIn("note", answer)
        form = self.ask("maisons", "wiktionnaire", lemma="maison", store=self.store_both)
        self.assertEqual((form["entry"], form["note"]), ("maison", "maisons → maison"))
        self.assertTrue(form["url"].startswith("https://fr.wiktionary.org/wiki/maison#"))
        books = self.ask("maison", "gutenberg", store=self.store_both)
        self.assertEqual((len(books["etymology"]), books["words"][0]["word"]), (1, "toit"))
        with self.assertRaises(lookup.Missing):
            self.ask("maison", "wiktionnaire")
        with self.assertRaises(lookup.BadRequest):
            self.ask("maison", "ailleurs")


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

    def test_around_route(self):
        answer, body = self.ask("/api/around?w=maison&source=gutenberg")
        self.assertEqual((answer.status, json.loads(body)["missing"]), (503, "gutenberg"))
        build_lexique_into(self.manager.folder, COLUMNS + "\n" + ROWS + MORE_ROWS)
        catalog = catalog_csv([row(10, "Le Roman du toit", "Durand, Paul, 1800-1870", "Fiction")])
        build_gutenberg_into(self.manager.folder, files={"catalog": catalog, 10: BOOK.encode("utf-8")})
        self.assertEqual(self.json("/api/around?w=maison&source=gutenberg")["words"][0]["word"], "toit")
        self.assertEqual(self.ask("/api/around?w=cheval&source=gutenberg")[0].status, 404)


if __name__ == "__main__":
    unittest.main()
