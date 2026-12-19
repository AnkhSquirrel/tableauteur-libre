"""The thesaurus and WOLF builds, and the Synonymes lookup (lookup/synonyms.py): the clique ranking, the groups by
meaning, the three sources. On files written for the tests in each format (made-up synonym lists, never an excerpt
of the real files)."""
import gzip
import io
import itertools
import json
import random
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tableauteur_libre import lookup  # noqa: E402
from tableauteur_libre.lookup import synonyms  # noqa: E402
from tableauteur_libre.resources import build, build_thesaurus, build_wolf  # noqa: E402
from tableauteur_libre.resources.catalog import BY_ID  # noqa: E402
from test_lexique import COLUMNS, ROWS, FakeManager, build_lexique_into  # noqa: E402
from test_server import ServerCase  # noqa: E402
from test_wiktionnaire import build_wiktionnaire_into, dump, fr  # noqa: E402

# A small thesaurus: "maison" has two shades (a building, a family), and "logis", "demeure", "abri" are all
# synonyms of each other.
THESAURUS = """UTF-8
maison|2
(Nom)|logis|demeure|abri|famille|lignée|bicoque
(nom)|foyer
logis|1
(Nom)|maison|demeure|abri
demeure|1
(Nom)|maison|logis|abri|séjour
abri|1
(Nom)|logis|demeure|refuge
famille|1
(Nom)|lignée|maison|foyer
lignée|1
(Nom)|famille|foyer
plier|1
(Verbe)|courber|plier(se)|accroupir(s')|plier
broken|x
"""

WOLF = """# WOLF (Wordnet Libre du Français)\tfra\thttp://example.invalid\tCeCILL-C
00000001-n\tfra:lemma\tmaison
00000001-n\tfra:lemma\tdemeure
00000001-n\tfra:lemma\tlogis
00000002-n\tfra:lemma\tmaison
00000002-n\tfra:lemma\tfamille
00000003-n\tfra:lemma\tmaison
00000003-n\tfra:lemma\tdemeure
00000003-n\tfra:lemma\tlogis
00000004-n\tfra:other\tignoré
"""


def fetcher_of(data):
    def fetcher(url, dest, **options):
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(data)
        return {"url": url, "etag": None, "last_modified": None, "length": len(data)}
    return fetcher


def build_into(folder, rid, builder, data):
    resource = BY_ID[rid]
    ctx = build.Context(resource, folder, options={}, cancel=threading.Event(), report=lambda *a: None,
                        fetcher=fetcher_of(data))
    build.run(resource, builder, ctx)


def oxt(text):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr(build_thesaurus.MEMBER, text)
        z.writestr("dictionaries/README_thes_fr.txt", "Lisez-moi inventé.")
    return buffer.getvalue()


class Cliques(unittest.TestCase):
    @staticmethod
    def graph(edges, nodes=()):
        adj = {n: set() for n in nodes}
        for a, b in edges:
            adj.setdefault(a, set()).add(b)
            adj.setdefault(b, set()).add(a)
        return adj

    def test_small_graph(self):
        adj = self.graph([("a", "b"), ("b", "c"), ("a", "c"), ("c", "d")], nodes=["e"])
        cliques = synonyms.maximal_cliques(adj)
        self.assertEqual(sorted(map(sorted, cliques)), [["a", "b", "c"], ["c", "d"], ["e"]])
        self.assertEqual(synonyms.scores(adj, cliques), {"a": 1, "b": 1, "c": 2, "d": 1, "e": 1})

    def test_against_brute_force(self):
        rng = random.Random(7)
        for _ in range(30):
            nodes = list(range(9))
            edges = [(a, b) for a, b in itertools.combinations(nodes, 2) if rng.random() < 0.45]
            adj = self.graph(edges, nodes)
            found = {frozenset(c) for c in synonyms.maximal_cliques(adj)}
            subsets = [frozenset(s) for k in range(1, 10) for s in itertools.combinations(nodes, k)
                       if all(b in adj[a] for a, b in itertools.combinations(s, 2))]
            maximal = {s for s in subsets if not any(s < t for t in subsets)}
            self.assertEqual(found, maximal)

    def test_limit(self):
        adj = self.graph([], nodes=range(10))
        self.assertEqual(len(synonyms.maximal_cliques(adj, limit=3)), 3)

    def test_groups(self):
        cliques = [{"a", "b", "c"}, {"c", "d"}, {"d", "e"}, {"f"}]
        groups, rest = synonyms.clique_groups(cliques, rank=lambda w: w)
        self.assertEqual((groups, rest), ([["a", "b", "c"], ["d", "e"]], ["f"]))


class Sources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        folder = cls.folder.name
        build_lexique_into(folder, COLUMNS + "\n" + ROWS)
        build_into(folder, "thesaurus", build_thesaurus.build, oxt(THESAURUS))
        build_into(folder, "wolf", build_wolf.build, WOLF.encode("utf-8"))
        entries = [fr("maison", "noun", "Nom commun", [{"glosses": ["Sens inventé."]}],
                      synonyms=[{"word": "logis", "sense": "Bâtiment", "sense_index": 1},
                                {"word": "baraque", "sense": "Bâtiment", "sense_index": 1, "tags": ["familiar"]},
                                {"word": "famille", "sense": "Lignée", "sense_index": 3},
                                {"word": "foyer"}],
                      antonyms=[{"word": "rue"}])]
        build_wiktionnaire_into(folder, gzip.compress(dump(entries)))
        cls.store = lookup.Store(FakeManager(folder))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def ask(self, word, source, lemma=""):
        return synonyms.synonyms_query(self.store, {"w": [word], "source": [source], "lemma": [lemma]})

    def test_thesaurus_build(self):
        meta = build.read_meta(Path(self.folder.name) / "thesaurus.sqlite3")
        self.assertEqual((meta["lines"], meta["licence_spdx"]), ("8", "LGPL-2.1-or-later"))
        self.assertEqual(build_thesaurus.tidy("plier(se)"), "se plier")
        self.assertEqual(build_thesaurus.tidy("accroupir(s')"), "s'accroupir")
        plier = self.ask("plier", "thesaurus")
        self.assertEqual([g["words"] for g in plier["groups"]], [["courber", "se plier", "s'accroupir"]])

    def test_thesaurus_ranking_and_groups(self):
        maison = self.ask("maison", "thesaurus")
        self.assertEqual(maison["count"], 7)
        closest = {c["word"]: c["score"] for c in maison["closest"]}
        # logis, demeure and abri form one clique; famille, lignée and foyer another.
        self.assertEqual(closest, {"logis": 1, "demeure": 1, "abri": 1, "famille": 1, "lignée": 1, "foyer": 1,
                                   "bicoque": 1})
        groups = [sorted(g["words"]) for g in maison["groups"]]
        self.assertIn(["abri", "demeure", "logis"], groups)
        self.assertIn(["famille", "foyer", "lignée"], groups)
        self.assertEqual(maison["groups"][-1], {"label": "Autres", "words": ["bicoque"]})
        self.assertEqual(maison["antonyms"], [])

    def test_wiktionnaire(self):
        maison = self.ask("maison", "wiktionnaire")
        self.assertEqual([(g["label"], g["words"]) for g in maison["groups"]],
                         [("Bâtiment", ["logis", "baraque"]), ("Lignée", ["famille"]), ("Autres", ["foyer"])])
        self.assertEqual(maison["labels"], {"baraque": ["familier"]})
        self.assertEqual(maison["antonyms"], ["rue"])
        self.assertTrue(maison["url"].startswith("https://fr.wiktionary.org/wiki/maison"))

    def test_wolf(self):
        maison = self.ask("maison", "wolf")
        self.assertEqual([g["words"] for g in maison["groups"]], [["demeure", "logis"], ["famille"]])
        self.assertEqual({c["word"]: c["score"] for c in maison["closest"]}, {"demeure": 1, "logis": 1, "famille": 1})
        self.assertIsNone(maison["url"])

    def test_forms_ask_their_lemma(self):
        answer = self.ask("maisons", "thesaurus", lemma="maison")
        self.assertEqual((answer["word"], answer["asked"]), ("maison", "maisons"))
        with self.assertRaises(lookup.NotFound):
            self.ask("maisons", "thesaurus")
        with self.assertRaises(lookup.BadRequest):
            self.ask("maison", "elsewhere")


class Damaged(unittest.TestCase):
    def test_wrong_files_keep_no_database(self):
        with tempfile.TemporaryDirectory() as folder:
            for rid, builder, data in (("thesaurus", build_thesaurus.build, b"ISO8859-1\nmot|1\n(Nom)|autre\n"),
                                       ("thesaurus", build_thesaurus.build, oxt("UTF-8\n")),
                                       ("wolf", build_wolf.build, b"# something else\n")):
                with self.assertRaises(build.BuildError, msg=rid):
                    build_into(folder, rid, builder, data)
                self.assertFalse((Path(folder) / f"{rid}.sqlite3").exists())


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

    def test_synonyms_route(self):
        answer, body = self.ask("/api/synonyms?w=maison&source=thesaurus")
        self.assertEqual((answer.status, json.loads(body)["missing"]), (503, "thesaurus"))
        build_into(self.manager.folder, "thesaurus", build_thesaurus.build, THESAURUS.encode("utf-8"))  # the fallback
        self.assertEqual(self.json("/api/synonyms?w=maison&source=thesaurus")["count"], 7)
        self.assertEqual(self.ask("/api/synonyms?w=inconnu&source=thesaurus")[0].status, 404)
        self.assertEqual(self.ask("/api/synonyms?w=maison&source=nope")[0].status, 400)


if __name__ == "__main__":
    unittest.main()
