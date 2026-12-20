"""The Wiktionnaire build (resources/build_wiktionnaire.py) and the Définition lookup (lookup/definition.py), on
entries written for the tests in wiktextract's format: made-up senses, examples and references, never an excerpt
of the real extract."""
import gzip
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tableauteur_libre import lookup  # noqa: E402
from tableauteur_libre.lookup import definition, labels, quotes, words  # noqa: E402
from tableauteur_libre.resources import build, build_wiktionnaire  # noqa: E402
from tableauteur_libre.resources.catalog import BY_ID  # noqa: E402
from test_lexique import COLUMNS, ROWS, FakeManager, build_lexique_into  # noqa: E402
from test_server import ServerCase  # noqa: E402

LAST_MODIFIED = "Fri, 30 Oct 2026 10:00:00 GMT"


def fr(word, pos, title, senses, **more):
    return {"word": word, "lang_code": "fr", "lang": "Français", "pos": pos, "pos_title": title,
            "senses": senses, "categories": ["Catégorie inventée"], **more}


def infinitive_past(text):
    return {"form": text, "tags": ["infinitive", "past"], "source": "Conjugaison"}


ENTRIES = [
    fr("maison", "noun", "Nom commun", [
        {"glosses": ["Premier sens inventé."], "topics": ["architecture"], "tags": ["figuratively"],
         "raw_tags": ["Québec"], "categories": ["x"],
         "examples": [
             {"text": "Une maison de test.", "bold_text_offsets": [[4, 10]], "ref": "Auteur Inventé, Titre, 1900"},
             {"text": "Deuxième exemple."}, {"text": "Troisième exemple."}, {"text": ""}]},
        {"glosses": ["Premier sens inventé.", "Sous-sens inventé."], "tags": ["unknown-tag"]},
        {"glosses": []},
     ], tags=["feminine"], sounds=[{"ipa": "\\mɛ.zɔ̃\\"}, {"ipa": "\\mɛ.zɔ̃\\"}, {"audio": "a.ogg"}],
       etymology_texts=["Étymologie inventée."], derived=[{"word": "maisonnette"}], related=[{"word": "logis"}],
       synonyms=[{"word": "demeure", "sense": "Sens inventé", "sense_index": 1}, {"word": "foyer"}],
       antonyms=[{"word": "rue", "tags": ["rare"]}], translations=[{"word": "house", "lang_code": "en"}],
       anagrams=[{"word": "anomsi"}], forms=[{"form": "maisons", "tags": ["plural"], "ipas": ["\\x\\"]}],
       notes=["Une note inventée."]),
    fr("maisons", "noun", "Forme de nom commun", [
        {"glosses": ["Pluriel de maison."], "form_of": [{"word": "maison"}], "tags": ["form-of"]}]),
    fr("Maison", "name", "Nom propre", [{"glosses": ["Nom propre inventé."]}]),
    fr("Maisons", "name", "Nom propre", [{"glosses": ["Lieu inventé."]}]),
    fr("se lever", "verb", "Verbe", [{"glosses": ["Forme pronominale inventée."]}], tags=["pronominal"]),
    fr("prendre", "verb", "Verbe", [{"glosses": ["Sens inventé de prendre."]}],
       forms=[{"form": "prendre", "tags": ["infinitive", "present"]}, infinitive_past("avoir pris")]),
    fr("prit", "verb", "Forme de verbe", [
        {"glosses": ["Troisième personne inventée de prendre."], "form_of": [{"word": "prendre"}]}]),
    fr("aller", "verb", "Verbe", [{"glosses": ["Sens inventé d'aller."], "examples": [
        {"text": "Elle alla jusqu'à la maison du garde.", "ref": "Autrice Inventée, Roman inventé, 1951"},
        {"text": "Mout fu la maison bele.", "ref": "Texte ancien inventé, 1200", "translation": "Elle était belle."},
        {"text": "Une maison sans date.", "ref": "Revue inventée"},
        {"text": "Un exemple de maison sans référence."}]}], forms=[infinitive_past("être allé")]),
    fr("monter", "verb", "Verbe", [{"glosses": ["Sens inventé de monter."], "examples": [
        {"text": "Il monta vers la maison sans un mot.",
         "ref": "Auteur Étranger Inventé, Roman inventé, 1980, traduit de l’anglais par Traductrice Inventée"},
        {"text": "On monta la côte jusqu'au village.", "ref": "Revue des traditions inventées, 1990"}]}],
       forms=[infinitive_past("avoir monté"), infinitive_past("être monté")]),
    fr("lever", "verb", "Verbe", [{"glosses": ["Sens inventé de lever."]}],
       forms=[infinitive_past("s’être levé"), infinitive_past("avoir levé")]),
    fr("s’enfuir", "verb", "Variante typographique", [
        {"glosses": ["Variante de s'enfuir."], "alt_of": [{"word": "s'enfuir"}]}]),
    fr("pomme de terre", "noun", "Locution nominale", [{"glosses": ["Tubercule inventé."], "examples": [
        {"text": "Il planta des pommes de terre derrière la maison.", "ref": "Auteur Inventé, Récit, 2003, page 1999"},
        {"text": "Elle alla jusqu’à la  maison du garde.", "ref": "Autrice Inventée, Roman inventé, 1951"}]}]),
    fr("gloubi", "noun", "Nom commun", [{"glosses": []}]),  # nothing to show
]
OTHERS = [
    {"word": "house", "lang_code": "en", "lang": "Anglais", "pos": "noun", "senses": [{"glosses": ["Maison."]}],
     "translations": [{"word": "maison", "lang_code": "fr"}]},  # has the French marker, but is not French
    {"word": "Haus", "lang_code": "de", "pos": "noun", "senses": [{"glosses": ["Maison."]}]},
]


def dump(entries):
    return "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries).encode("utf-8")


def build_wiktionnaire_into(folder, data):
    resource = BY_ID["wiktionnaire"]

    def fetcher(url, dest, **options):
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(data)
        return {"url": url, "etag": '"v1"', "last_modified": LAST_MODIFIED, "length": len(data)}

    steps = []
    ctx = build.Context(resource, folder, options={}, cancel=threading.Event(),
                        report=lambda *a: steps.append(a), fetcher=fetcher)
    build.run(resource, build_wiktionnaire.build, ctx)
    return steps


def sample():
    lines = dump(OTHERS[:1] + ENTRIES[:3]) + b"{not json\n" + dump(OTHERS[1:] + ENTRIES[3:])
    return gzip.compress(lines)


class Wiktionnaire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.steps = build_wiktionnaire_into(cls.folder.name, sample())
        cls.store = lookup.Store(FakeManager(cls.folder.name))
        cls.db = sqlite3.connect(Path(cls.folder.name) / "wiktionnaire.sqlite3")

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls.folder.cleanup()

    def define(self, word):
        return definition.definition_query(self.store, {"w": [word]})

    def test_meta_and_counts(self):
        meta = build.read_meta(Path(self.folder.name) / "wiktionnaire.sqlite3")
        self.assertEqual((meta["version"], meta["licence_spdx"]), ("2026-10-30", "CC-BY-SA-4.0"))
        self.assertEqual((meta["entries"], meta["inflections"], meta["links"]), ("10", "2", "3"))
        self.assertEqual(json.loads(meta["files"])["fr-extract.jsonl.gz"]["etag"], '"v1"')
        fractions = [s[2] for s in self.steps]
        self.assertEqual(fractions, sorted(fractions))
        self.assertFalse((Path(self.folder.name) / "downloads" / "wiktionnaire").exists())

    def test_only_french_entries_without_what_is_not_used(self):
        rows = self.db.execute("SELECT word, data FROM entries").fetchall()
        self.assertNotIn("house", [w for w, _ in rows])
        data = definition.load(dict(rows)["maison"])
        for gone in ("translations", "anagrams", "categories", "sounds", "lang", "synonyms"):
            self.assertNotIn(gone, data)
        self.assertNotIn("categories", data["senses"][0])
        self.assertEqual(data["ipa"], ["\\mɛ.zɔ̃\\"])
        self.assertEqual(data["forms"], [{"form": "maisons", "tags": ["plural"]}])
        self.assertEqual((data["derived"], data["related"]), (["maisonnette"], ["logis"]))
        self.assertEqual(len(data["senses"]), 2)  # the sense without a gloss or an example is left out
        self.assertEqual(len(data["senses"][0]["examples"]), 3)  # the empty example too

    def test_links_and_auxiliaries(self):
        links = self.db.execute("SELECT word, kind, sense, sense_index, labels FROM links ORDER BY rowid").fetchall()
        self.assertEqual(links, [("demeure", "syn", "Sens inventé", 1, None), ("foyer", "syn", None, None, None),
                                 ("rue", "ant", None, None, '{"tags": ["rare"]}')])
        aux = dict((verb, a) for verb, a in self.db.execute("SELECT verb, aux FROM auxiliaries"))
        self.assertEqual(aux, {"prendre": "avoir", "aller": "être", "monter": "avoir être", "lever": "avoir"})

    def test_definition(self):
        answer = self.define("maison")
        self.assertEqual(answer["url"], "https://fr.wiktionary.org/wiki/maison#Fran%C3%A7ais")
        self.assertEqual([e["word"] for e in answer["entries"]], ["maison", "Maison"])
        entry = answer["entries"][0]
        self.assertEqual((entry["title"], entry["tags"], entry["notes"]), ("Nom commun", ["féminin"], ["Une note inventée."]))
        first, sub = entry["senses"]
        self.assertEqual((first["gloss"], first["depth"]), ("Premier sens inventé.", 0))
        self.assertEqual(first["labels"], ["architecture", "figuré", "Québec"])
        self.assertEqual(first["examples"][0], {"text": "Une maison de test.", "bold": [[4, 10]],
                                                "ref": "Auteur Inventé, Titre, 1900"})
        self.assertEqual((sub["gloss"], sub["depth"], sub["labels"]), ("Sous-sens inventé.", 1, []))

    def test_forms_lead_to_their_word(self):
        answer = self.define("maisons")
        self.assertEqual(answer["forms"], [{"form": "maisons", "gloss": "Pluriel de maison.", "lemma": "maison"}])
        self.assertEqual([e["word"] for e in answer["entries"]], ["maison", "Maisons"])
        self.assertEqual(self.define("prit")["entries"][0]["word"], "prendre")
        with self.assertRaises(lookup.NotFound):  # only a typographic variant of itself, which has no entry here
            self.define("s'enfuir")

    def test_pronominal_verbs_and_unknown_words(self):
        se_lever = self.define("se lever")
        self.assertEqual((se_lever["word"], [e["word"] for e in se_lever["entries"]]), ("se lever", ["se lever", "lever"]))
        s_enfuir = self.define("s'aller")  # no entry for the pronominal verb: the verb's
        self.assertEqual((s_enfuir["word"], [e["word"] for e in s_enfuir["entries"]]), ("aller", ["aller"]))
        self.assertEqual(self.define("Pomme de terre")["entries"][0]["word"], "pomme de terre")
        for word in ("inconnu", "gloubi"):
            with self.assertRaises(lookup.NotFound, msg=word):
                self.define(word)
        with self.assertRaises(lookup.BadRequest):
            self.define("")

    def test_labels(self):
        self.assertEqual(labels.label_list(["familiar", "nope"], ["botany"], ["Belgique", "familier"]),
                         ["botanique", "familier", "Belgique"])

    def test_quotations(self):
        """Examples with a reference, each once, not in old French nor from a translation; those of the last 70
        years first, those without a year last."""
        meta = build.read_meta(Path(self.folder.name) / "wiktionnaire.sqlite3")
        self.assertEqual((meta["quotes"], meta["translated"], meta["format"]), ("5", "1", "3"))
        answer = quotes.quotes(self.store, "maison", ["maison"])
        refs = [(q["entry"], q["ref"]) for q in answer["excerpts"]]
        self.assertEqual(refs[0], ("pomme de terre", "Auteur Inventé, Récit, 2003, page 1999"))
        self.assertEqual(sorted(refs[1:3]), [("aller", "Autrice Inventée, Roman inventé, 1951"),
                                             ("maison", "Auteur Inventé, Titre, 1900")])
        self.assertEqual(refs[3], ("aller", "Revue inventée"))
        first = answer["excerpts"][0]
        self.assertEqual([first["text"][a:b] for a, b in first["marks"]], ["maison"])
        self.assertEqual(first["url"], "https://fr.wiktionary.org/wiki/pomme_de_terre#Fran%C3%A7ais")
        self.assertEqual((answer["total"], answer["more"], answer["capped"]), (4, False, False))
        monta = quotes.quotes(self.store, "monter", ["monta"])
        self.assertEqual([q["ref"] for q in monta["excerpts"]], ["Revue des traditions inventées, 1990"])
        translated = self.define("monter")["entries"][0]["senses"][0]["examples"][0]
        self.assertEqual(translated["text"], "Il monta vers la maison sans un mot.")  # Définition keeps it
        alla = quotes.quotes_query(self.store, {"w": ["aller"], "f": ["alla|allèrent"]})
        self.assertEqual([q["text"] for q in alla["excerpts"]], ["Elle alla jusqu'à la maison du garde."])
        self.assertEqual(quotes.quotes(self.store, "maison", ["maison"], offset=20)["excerpts"], [])
        with self.assertRaises(lookup.NotFound):
            quotes.quotes(self.store, "bele", ["bele"])
        with self.assertRaises(lookup.BadRequest):
            quotes.quotes_query(self.store, {"w": [""]})

    def test_references_to_a_translation(self):
        translated = build_wiktionnaire.translated
        for ref in ("Auteur Inventé, Roman, 1950 ; traduit du russe par Traducteur Inventé, 1960",
                    "Autrice Inventée, Titre, trad. Inventé, page 12",
                    "Auteur Inventé (trad), Titre inventé",
                    "Auteur Inventé, Titre, traduction d’Autrice Inventée, 2001",
                    "Titre inventé, texte établi et traduit du latin par Inventé, 1848",
                    "Auteur Inventé, Titre, nouvelle traduction, 1999",
                    "Inventé traduisant Auteur Inventé, Revue inventée, 1855",
                    "Titres inventés, traduicts en françois par Inventé, 1550",
                    "Auteur Inventé, Titre, translated by Inventé, 1910",
                    "Auteur Inventé, Titre, adapté de l'américain par Inventé, 1946"):
            self.assertTrue(translated(ref), ref)
        for ref in ("Autrice Inventée, Traditions inventées, 1977",
                    "Auteur Inventé, Traduire l'intraduisible, 2010",
                    "Revue inventée de traductologie, 2001",
                    "Auteur Inventé, Mémoires d'un trader, 2010",
                    "Auteur Inventé, Une maison adaptée aux enfants, 2015"):
            self.assertFalse(translated(ref), ref)

    def test_years_of_references(self):
        year_of = build_wiktionnaire.year_of
        self.assertEqual(year_of("Auteur Inventé, Titre, 1887, page 1234"), 1887)
        self.assertEqual(year_of("Titre inventé, n° 1934, 3 mai 1901"), 1901)
        self.assertEqual(year_of("Revue inventée, 1900-1910"), 1910)
        self.assertEqual(year_of("Éditeur inventé, 1999, ISBN 2-7071-1234-5"), 1999)
        self.assertIsNone(year_of("Sans date, p. 1850"))
        self.assertIsNone(year_of("Roman inventé, 9999"))


class Resolve(unittest.TestCase):
    """A word Lexique does not have, but the Wiktionnaire does, is known."""

    def test_headwords(self):
        with tempfile.TemporaryDirectory() as folder:
            build_lexique_into(folder, COLUMNS + "\n" + ROWS)
            store = lookup.Store(FakeManager(folder))
            self.assertFalse(words.resolve(store, "pomme de terre")["known"])
            build_wiktionnaire_into(folder, sample())
            answer = words.resolve(store, "pomme de terre")
            self.assertEqual((answer["known"], answer["entry"], answer["verb"]), (True, "pomme de terre", False))
            self.assertEqual(words.resolve(store, "maisson")["close"][0], "maison")


class Older(unittest.TestCase):
    def test_a_database_without_quotations_has_none(self):
        """Built by an older version: Exemples asks its next source."""
        with tempfile.TemporaryDirectory() as folder:
            build_wiktionnaire_into(folder, sample())
            db = sqlite3.connect(Path(folder) / "wiktionnaire.sqlite3")
            db.executescript("DROP TABLE quotes; DROP TABLE quote_refs;")
            db.close()
            with self.assertRaises(lookup.NotFound):
                quotes.quotes(lookup.Store(FakeManager(folder)), "maison", ["maison"])


class Damaged(unittest.TestCase):
    def test_a_damaged_file_keeps_no_database(self):
        with tempfile.TemporaryDirectory() as folder:
            data = sample()
            with self.assertRaises(build.BuildError):
                build_wiktionnaire_into(folder, data[:len(data) // 2])
            self.assertFalse((Path(folder) / "wiktionnaire.sqlite3").exists())
            self.assertFalse((Path(folder) / "wiktionnaire.sqlite3.tmp").exists())
            with self.assertRaises(build.BuildError):  # no French entry at all
                build_wiktionnaire_into(folder, gzip.compress(dump(OTHERS)))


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

    def test_definition_route(self):
        answer, body = self.ask("/api/definition?w=maison")
        self.assertEqual((answer.status, json.loads(body)["missing"]), (503, "wiktionnaire"))
        build_wiktionnaire_into(self.manager.folder, sample())
        self.assertEqual(self.json("/api/definition?w=maisons")["forms"][0]["lemma"], "maison")
        self.assertEqual(self.ask("/api/definition?w=" + urllib.parse.quote("inconnu"))[0].status, 404)
        self.assertEqual(self.ask("/api/definition?w=")[0].status, 400)
        self.assertEqual(self.json("/api/quotes?w=maison&f=maison")["total"], 4)
        self.assertEqual(self.ask("/api/quotes?w=maison&offset=x")[0].status, 400)


class Bold(unittest.TestCase):
    def test_whole_words(self):
        from tableauteur_libre.lookup.definition import whole_words
        text = "Il s’est laissé prendre. La garde a pris le chat."
        spans = [[m, m + 1] for m in range(len(text)) if text[m] == "a"] + [[16, 23], [36, 40]]
        self.assertEqual([text[a:b] for a, b in whole_words(text, spans)], ["a", "prendre", "pris"])
        self.assertEqual(whole_words("court", [[0, 9]]), [])


if __name__ == "__main__":
    unittest.main()
