"""The Project Gutenberg build (choice of books, texts cut into sentences, index, frequencies) and Exemples
(lookup/examples.py), on a catalog and texts written for the tests: made-up authors, titles and sentences."""
import gzip
import json
import sys
import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tableauteur_libre import lookup  # noqa: E402
from tableauteur_libre.lookup import examples  # noqa: E402
from tableauteur_libre.resources import build, build_gutenberg as g  # noqa: E402
from tableauteur_libre.resources.catalog import BY_ID  # noqa: E402
from tableauteur_libre.resources.download import DownloadError  # noqa: E402
from test_lexique import COLUMNS, ROWS, FakeManager, build_lexique_into  # noqa: E402
from test_server import ServerCase  # noqa: E402

YEAR = date.today().year - g.YEARS
HEADER = "*** START OF THE PROJECT GUTENBERG EBOOK UN LIVRE INVENTÉ ***\n\nProduced by Personne.\n\n"
FOOTER = "\n\n*** END OF THE PROJECT GUTENBERG EBOOK UN LIVRE INVENTÉ ***\n\nLicence text, never indexed.\n"


def row(n, title, authors, subjects="", shelves="", lang="fr", kind="Text"):
    return {"Text#": str(n), "Type": kind, "Issued": "2001-01-01", "Title": title, "Language": lang,
            "Authors": authors, "Subjects": subjects, "LoCC": "", "Bookshelves": shelves}


CATALOG_ROWS = [
    row(10, "Le Roman de la maison", "Durand, Paul, 1800-1870", "French fiction -- 19th century"),
    row(11, "Les Nouvelles du port", f"Martin, Jeanne, 1850-{YEAR}; Lenoir, Ali, 1860-1990 [Illustrator]",
        shelves="Category: Short Stories"),
    row(12, "Essai sur les maisons", "Petit, Louis, 1790-1850; Grand, Anne, 1801-1860 [Editor]"),
    row(20, "Roman trop récent", f"Durand, Paul, 1900-{YEAR + 1}", "Fiction"),
    row(21, "Roman traduit", "Smith, John, 1800-1850; Dupont, Jean, 1820-1880 [Translator]", "Fiction"),
    row(22, "Traduction sans traducteur", "Muller, Hans, 1800-1850", "German fiction -- Translations into French"),
    row(23, "Dictionnaire des maisons", "Petit, Louis, 1790-1850", "French language -- Dictionaries"),
    row(24, "Roman érotique", "Petit, Louis, 1790-1850", "Erotic stories"),
    row(25, "Auteur sans dates", "Inconnu, Pierre", "Fiction"),
    row(26, "Auteur vivant", "Jeune, Marie, 1980-", "Fiction"),
    row(27, "Livre anglais", "Durand, Paul, 1800-1870", "Fiction", lang="en"),
    row(28, "Un son", "Durand, Paul, 1800-1870", "Fiction", kind="Sound"),
    row(29, "Ouvrage collectif", "Various", "Fiction"),
    row(30, "Roman perdu", "Durand, Paul, 1800-1870", "Fiction"),
    row(31, "Roman sans accents", "Durand, Paul, 1800-1870", "Fiction"),
]


def catalog_csv(rows=CATALOG_ROWS):
    import csv
    import io
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


ROMAN = HEADER + """CHAPITRE PREMIER

La maison était au bout du chemin, et personne n'y venait jamais le soir.

— Ah! dit-il, je pris la route avant l'aube, comme M. Durand me l'avait conseillé.

Elle prit son manteau et sortit sans un mot. Il prit la lampe, puis il descendit à la cave. Nous prîmes le
dernier train de la nuit pour revenir à la maison.

Table des matières ....... 5

Le cœur battant, elle a été jusqu'à la porte de la maison. Son coeur ne battait plus si fort après.
""" + FOOTER

NOUVELLES = HEADER + """Le port était calme ce matin-là, et la maison du pêcheur dormait encore.

J'ai pris le bateau avant le jour, et tu as pris le chemin des dunes jusqu'au phare.

Il était une fois une maison très ancienne, au bord de la mer, que le vent visitait.
""" + FOOTER

ESSAI = HEADER + """Une maison se juge à ses fondations, disait-on autrefois dans les campagnes.

L'été dernier, la maison a été repeinte entièrement par des ouvriers venus de loin.
""" + FOOTER

TEXTS = {10: gzip.compress(ROMAN.encode("utf-8")), 11: NOUVELLES.encode("utf-8"), 12: ESSAI.encode("utf-8"),
         31: (HEADER + "Ceci est un texte sans aucun accent, ce qui arrive avec un mauvais encodage du fichier."
              + FOOTER).encode("utf-8")}


def fetcher_for(files, missing=()):
    """A fake downloader: the catalog, then each text by its URL; DownloadError for those in `missing` or unknown."""
    def fetcher(url, dest, **options):
        if url == BY_ID["gutenberg"].files[0].url:
            data = files["catalog"]
        else:
            n = int(url.rsplit("/pg", 1)[1].split(".")[0])
            if n in missing or n not in files:
                raise DownloadError(f"HTTP 404 : {url}")
            data = files[n]
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(data)
        return {"url": url, "etag": None, "last_modified": None, "length": len(data)}
    return fetcher


def build_gutenberg_into(folder, options=None, files=None, missing=()):
    resource = BY_ID["gutenberg"]
    files = files or {"catalog": catalog_csv(), **TEXTS}
    ctx = build.Context(resource, folder, options={"set": "tous", "max_books": 0, **(options or {})},
                        cancel=threading.Event(), report=lambda *a: None, fetcher=fetcher_for(files, missing))
    build.run(resource, g.build, ctx)


class Catalog(unittest.TestCase):
    def test_people(self):
        self.assertEqual(g.parse_person("Hugo, Victor, 1802-1885"),
                         {"name": "Hugo, Victor", "years": "1802-1885", "role": "author", "death": 1885})
        self.assertEqual(g.parse_person("Krasinski, Valerian, Count, 1780?-1855")["death"], 1855)
        self.assertEqual(g.parse_person("Homère, 751? BCE-651? BCE")["death"], -651)
        self.assertEqual(g.parse_person("Lenoir, Ali, 1860-1990 [Illustrator]")["role"], "illustrator")
        self.assertIsNone(g.parse_person("Jeune, Marie, 1980-")["death"])
        self.assertIsNone(g.parse_person("Anonymous")["death"])
        self.assertEqual(g.parse_person("Dupont, Jean, 1500-approximately 1560")["death"], 1560)
        self.assertEqual(g.display_name("Hugo, Victor"), "Victor Hugo")
        self.assertEqual(g.display_name("Stendhal"), "Stendhal")

    def test_choice(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pg_catalog.csv"
            path.write_bytes(catalog_csv())
            tous = g.read_catalog(path, YEAR, "tous")
            self.assertEqual([b["id"] for b in tous], [10, 11, 12, 30, 31])
            self.assertEqual([b["id"] for b in g.read_catalog(path, YEAR, "romans")], [10, 11, 30, 31])
            self.assertEqual([b["id"] for b in g.read_catalog(path, YEAR, "tous", limit=2)], [10, 11])
            # The illustrator does not count; the death in YEAR does, as it should; the editor too.
            nouvelles = tous[1]
            self.assertEqual((nouvelles["authors"], nouvelles["dates"]), ("Jeanne Martin", f"1850-{YEAR}"))
            self.assertEqual(g.read_catalog(path, YEAR - 1, "tous")[1]["id"], 12)
            self.assertEqual(tous[2]["authors"], "Louis Petit")
            path.write_text("a,b\n1,2\n", encoding="utf-8")
            with self.assertRaises(build.BuildError):
                g.read_catalog(path, YEAR)

    def test_died_for_france(self):
        """An author "mort pour la France" counts 30 more years; a namesake who died another year does not."""
        self.assertEqual(g.surname_key("Saint-Exupéry, Antoine de"), "saintexupery")
        mplf = row(40, "Un livre", "Saint-Exupéry, Antoine de, 1900-1944", "Fiction")
        self.assertIsNone(g.select(mplf, 1955))
        self.assertIsNone(g.select(mplf, 1944 + g.EXTRA_YEARS - 1))
        self.assertEqual(g.select(mplf, 1944 + g.EXTRA_YEARS)["id"], 40)
        self.assertEqual(g.select(row(41, "Un livre", "Prévost, Marcel, 1862-1941", "Fiction"), 1955)["id"], 41)
        self.assertEqual(g.select(row(42, "Un livre", "Durand, Paul, 1880-1944", "Fiction"), 1955)["id"], 42)


class Texts(unittest.TestCase):
    def test_strip(self):
        body = g.strip_gutenberg("Header\n" + ROMAN)
        self.assertTrue(body.startswith("CHAPITRE PREMIER"))
        self.assertNotIn("Licence text", body)
        self.assertNotIn("Produced by", body)
        self.assertIsNone(g.strip_gutenberg("Pas un fichier du Project Gutenberg."))

    def test_sentences(self):
        found = [s for p in g.paragraphs(g.strip_gutenberg(ROMAN)) for s in g.sentences(p)]
        self.assertEqual(found[:4], [
            "La maison était au bout du chemin, et personne n'y venait jamais le soir.",
            "— Ah! dit-il, je pris la route avant l'aube, comme M. Durand me l'avait conseillé.",
            "Elle prit son manteau et sortit sans un mot.",
            "Il prit la lampe, puis il descendit à la cave.",
        ])
        self.assertFalse(any("Table des matières" in s or "CHAPITRE" in s for s in found))
        self.assertEqual([s for p in g.paragraphs("CHAPITRE VII Comment une vieille prit soin de Candide.")
                          for s in g.sentences(p)], ["Comment une vieille prit soin de Candide."])
        contents = ("CHAPITRE I Comment la maison fut bâtie au bord du chemin.\n CHAPITRE II Ce que virent les "
                    "voisins le premier soir.\n CHAPITRE III Comment la maison resta vide tout un hiver.")
        self.assertEqual(list(g.paragraphs(contents)), [])
        self.assertEqual([s for p in g.paragraphs("Il vit _le_ jardin[12] de Mr. Fogg, tout au fond.")
                          for s in g.sentences(p)], ["Il vit le jardin de Mr. Fogg, tout au fond."])

    def test_readable(self):
        self.assertTrue(g.readable(ROMAN))
        self.assertFalse(g.readable("Il etait une fois un texte sans accents. " * 40))


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        folder = cls.folder.name
        build_lexique_into(folder, COLUMNS + "\n" + ROWS)
        build_gutenberg_into(folder, missing={30})
        cls.store = lookup.Store(FakeManager(folder))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def ask(self, word, forms="", romans="1", offset="0"):
        return examples.examples_query(self.store, {"w": [word], "f": [forms], "romans": [romans],
                                                    "offset": [offset]})

    def test_tables(self):
        db = build.open_ro(Path(self.folder.name) / "gutenberg.sqlite3")
        try:
            books = db.execute("SELECT id, romans, sentences > 0 FROM books ORDER BY id").fetchall()
            self.assertEqual(books, [(10, 1, 1), (11, 1, 1), (12, 0, 1)])
            freq = dict(db.execute("SELECT key, n FROM freq"))
            self.assertEqual((freq["maison"], freq["prit"]), (7, 2))
            self.assertNotIn("route", freq)  # not in the Lexique of the tests
        finally:
            db.close()
        meta = build.read_meta(Path(self.folder.name) / "gutenberg.sqlite3")
        self.assertEqual((meta["books"], meta["skipped"], meta["set"], meta["year"]), ("3", "2", "tous", str(YEAR)))
        self.assertIn(meta["fts"], ("fts5", "fts4"))
        self.assertNotIn("pg10.txt", json.loads(meta["files"]))

    def test_tense(self):
        answer = self.ask("prendre", "pris|prit|prîmes", romans="0")
        self.assertEqual(answer["books"], 2)  # "j'ai pris" in the other one
        self.assertEqual(len([e for e in answer["excerpts"] if e["book"] == 10]), 2)  # two of its four, at most
        for e in (e for e in answer["excerpts"] if e["book"] == 10):
            self.assertEqual((e["authors"], e["dates"], e["url"]),
                             ("Paul Durand", "1800-1870", "https://www.gutenberg.org/ebooks/10"))
            marked = [e["text"][a:b] for a, b in e["marks"]]
            self.assertTrue(marked and set(marked) <= {"pris", "prit", "prîmes", "Prit"}, marked)
        compound = self.ask("prendre", "ai pris|as pris", romans="0")
        self.assertEqual([e["book"] for e in compound["excerpts"]], [11])
        e = compound["excerpts"][0]
        self.assertEqual([e["text"][a:b] for a, b in e["marks"]], ["ai pris", "as pris"])

    def test_accents_and_ligatures(self):
        ete = self.ask("été", romans="0")
        self.assertEqual(sorted({e["book"] for e in ete["excerpts"]}), [10, 12])
        with self.assertRaises(lookup.NotFound):
            self.ask("ete")
        coeur = self.ask("cœur", romans="0")
        self.assertEqual([[e["text"][a:b] for a, b in e["marks"]] for e in coeur["excerpts"]], [["cœur"], ["coeur"]])

    def test_novels_and_pages(self):
        everything = self.ask("maison", romans="0")
        novels = self.ask("maison", romans="1")
        self.assertTrue(everything["both"])
        self.assertEqual((everything["books"], novels["books"]), (3, 2))
        self.assertEqual({e["book"] for e in novels["excerpts"]}, {10, 11})
        self.assertFalse(everything["more"])
        later = self.ask("maison", romans="0", offset="2")
        self.assertEqual(len({e["book"] for e in later["excerpts"]}), 1)
        self.assertEqual(self.ask("maison", romans="0")["excerpts"], everything["excerpts"])  # the same order
        with self.assertRaises(lookup.BadRequest):
            self.ask("maison", offset="x")

    def test_failures(self):
        with tempfile.TemporaryDirectory() as folder:
            build_lexique_into(folder, COLUMNS + "\n" + ROWS)
            many = [row(100 + i, f"Roman {i}", "Durand, Paul, 1800-1870", "Fiction") for i in range(g.FAILURES_MAX)]
            with self.assertRaises(build.BuildError):
                build_gutenberg_into(folder, files={"catalog": catalog_csv(many)})
            self.assertFalse((Path(folder) / "gutenberg.sqlite3").exists())
            with self.assertRaises(build.BuildError):
                build_gutenberg_into(folder, files={"catalog": b"Text#,Authors\n"})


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

    def test_examples_route(self):
        answer, body = self.ask("/api/examples?w=maison")
        self.assertEqual((answer.status, json.loads(body)["missing"]), (503, "gutenberg"))
        build_lexique_into(self.manager.folder, COLUMNS + "\n" + ROWS)
        build_gutenberg_into(self.manager.folder)
        self.assertEqual(self.json("/api/examples?w=prendre&f=ai%20pris&romans=0")["books"], 1)
        self.assertEqual(self.ask("/api/examples?w=gloubi")[0].status, 404)
        self.assertEqual(self.ask("/api/examples?w=")[0].status, 400)


if __name__ == "__main__":
    unittest.main()
