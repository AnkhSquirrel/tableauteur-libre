"""The Verbiste build (resources/build_verbiste.py) and the conjugations (lookup/conjugation.py), on a tarball written
for the tests: a few verbs and templates in Verbiste's XML format, typed from the grammar, not taken from it."""
import gzip
import io
import json
import tarfile
import tempfile
import threading
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tableauteur_libre import lookup  # noqa: E402
from tableauteur_libre.lookup import conjugation  # noqa: E402
from tableauteur_libre.lookup.conjugation import elide  # noqa: E402
from tableauteur_libre.resources import build, build_verbiste  # noqa: E402
from tableauteur_libre.resources.catalog import BY_ID  # noqa: E402
from test_lexique import FakeManager  # noqa: E402
from test_server import ServerCase  # noqa: E402
from test_wiktionnaire import build_wiktionnaire_into, dump, fr, infinitive_past  # noqa: E402

E = ""  # a person the verb does not have

TEMPLATES = {
    ":avoir": {
        "infinitive": {"infinitive-present": ["avoir"]},
        "indicative": {"present": ["ai", "as", "a", "avons", "avez", "ont"],
                       "imperfect": ["avais", "avais", "avait", "avions", "aviez", "avaient"],
                       "future": ["aurai", "auras", "aura", "aurons", "aurez", "auront"],
                       "simple-past": ["eus", "eus", "eut", "eûmes", "eûtes", "eurent"]},
        "conditional": {"present": ["aurais", "aurais", "aurait", "aurions", "auriez", "auraient"]},
        "subjunctive": {"present": ["aie", "aies", "ait", "ayons", "ayez", "aient"],
                        "imperfect": ["eusse", "eusses", "eût", "eussions", "eussiez", "eussent"]},
        "imperative": {"imperative-present": ["aie", "ayons", "ayez"]},
        "participle": {"present-participle": ["ayant"], "past-participle": ["eu", "eus", "eue", "eues"]},
    },
    ":être": {
        "infinitive": {"infinitive-present": ["être"]},
        "indicative": {"present": ["suis", "es", "est", "sommes", "êtes", "sont"],
                       "imperfect": ["étais", "étais", "était", "étions", "étiez", "étaient"],
                       "future": ["serai", "seras", "sera", "serons", "serez", "seront"],
                       "simple-past": ["fus", "fus", "fut", "fûmes", "fûtes", "furent"]},
        "conditional": {"present": ["serais", "serais", "serait", "serions", "seriez", "seraient"]},
        "subjunctive": {"present": ["sois", "sois", "soit", "soyons", "soyez", "soient"],
                        "imperfect": ["fusse", "fusses", "fût", "fussions", "fussiez", "fussent"]},
        "imperative": {"imperative-present": ["sois", "soyons", "soyez"]},
        "participle": {"present-participle": ["étant"], "past-participle": ["été", E, E, E]},
    },
    "aim:er": {
        "infinitive": {"infinitive-present": ["er"]},
        "indicative": {"present": ["e", "es", "e", "ons", "ez", "ent"],
                       "imperfect": ["ais", "ais", "ait", "ions", "iez", "aient"],
                       "future": ["erai", "eras", "era", "erons", "erez", "eront"],
                       "simple-past": ["ai", "as", "a", "âmes", "âtes", "èrent"]},
        "conditional": {"present": ["erais", "erais", "erait", "erions", "eriez", "eraient"]},
        "subjunctive": {"present": ["e", "es", "e", "ions", "iez", "ent"],
                        "imperfect": ["asse", "asses", "ât", "assions", "assiez", "assent"]},
        "imperative": {"imperative-present": ["e", "ons", "ez"]},
        "participle": {"present-participle": ["ant"], "past-participle": ["é", "és", "ée", "ées"]},
    },
    ":aller": {
        "indicative": {"present": ["vais", "vas", "va", "allons", "allez", "vont"]},
        "imperative": {"imperative-present": ["va", "allons", "allez"]},
        "participle": {"present-participle": ["allant"], "past-participle": ["allé", "allés", "allée", "allées"]},
    },
    "fu:ir": {  # Verbiste gives only "fui": the participle of an intransitive verb
        "indicative": {"present": ["is", "is", "it", "yons", "yez", "ient"]},
        "participle": {"present-participle": ["yant"], "past-participle": ["i", E, E, E]},
    },
    "as:seoir": {"indicative": {"present": [["sieds", "sois"], "sieds", "sied", "seyons", "seyez", "seyent"]}},
    "pl:euvoir": {
        "indicative": {"present": [E, E, "eut", E, E, "euvent"]},
        "participle": {"present-participle": ["euvant"], "past-participle": ["u", E, E, E]},
    },
}
VERBS = [("avoir", ":avoir", False), ("être", ":être", False), ("aimer", "aim:er", False),
         ("laver", "aim:er", False), ("hâter", "aim:er", True), ("habiter", "aim:er", False),
         ("monter", "aim:er", False), ("bavarder", "aim:er", False), ("aller", ":aller", False),
         ("enfuir", "fu:ir", False), ("asseoir", "as:seoir", False), ("pleuvoir", "pl:euvoir", False)]


def person(p):
    forms = p if isinstance(p, list) else [p] if p else []
    return "<p>" + "".join(f"<i>{f}</i>" for f in forms) + "</p>"


def conjugation_xml():
    out = ['<?xml version="1.0"?>\n<conjugation-fr>']
    for name, moods in TEMPLATES.items():
        out.append(f'<template name="{name}">')
        for mood, tenses in moods.items():
            out.append(f"<{mood}>" + "".join(f"<{t}>{''.join(map(person, ps))}</{t}>" for t, ps in tenses.items())
                       + f"</{mood}>")
        out.append("</template>")
    out.append("</conjugation-fr>")
    return "\n".join(out).encode("utf-8")


def verbs_xml():
    rows = "".join(f"<v><i>{v}</i><t>{t}</t>{'<aspirate-h/>' if h else ''}</v>" for v, t, h in VERBS)
    return f'<?xml version="1.0"?>\n<verbs-fr>{rows}</verbs-fr>'.encode("utf-8")


def tarball(files):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def sample():
    return tarball({build_verbiste.VERBS: verbs_xml(), build_verbiste.TEMPLATES: conjugation_xml()})


def build_verbiste_into(folder, data):
    resource = BY_ID["verbiste"]

    def fetcher(url, dest, **options):
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(data)
        return {"url": url, "etag": None, "last_modified": None, "length": len(data)}

    ctx = build.Context(resource, folder, options={}, cancel=threading.Event(), report=lambda *a: None,
                        fetcher=fetcher)
    build.run(resource, build_verbiste.build, ctx)


def lines(answer, voice, mood, tense):
    v = next(x for x in answer["voices"] if x["id"] == voice)
    m = next(x for x in v["moods"] if x["id"] == mood)
    return [r["text"] for r in next(x for x in m["tenses"] if x["id"] == tense)["rows"]]


class Conjugation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        build_verbiste_into(cls.folder.name, sample())
        cls.store = lookup.Store(FakeManager(cls.folder.name))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def conj(self, word):
        return conjugation.conjugate(self.store, word)

    def test_meta(self):
        meta = build.read_meta(Path(self.folder.name) / "verbiste.sqlite3")
        self.assertEqual((meta["verbs"], meta["templates"], meta["licence_spdx"]), ("12", "7", "GPL-2.0-or-later"))

    def test_active_voice(self):
        aimer = self.conj("aimer")
        self.assertEqual((aimer["aux"], aimer["aux_from"]), ("avoir", "liste"))
        self.assertEqual(lines(aimer, "active", "indicatif", "present")[:3], ["j'aime", "tu aimes", "il aime"])
        self.assertEqual(lines(aimer, "active", "indicatif", "passe-compose")[0], "j'ai aimé")
        self.assertEqual(lines(aimer, "active", "indicatif", "plus-que-parfait")[3], "nous avions aimé")
        self.assertEqual(lines(aimer, "active", "subjonctif", "present")[:3], ["que j'aime", "que tu aimes", "qu'il aime"])
        self.assertEqual(lines(aimer, "active", "subjonctif", "passe")[0], "que j'aie aimé")
        self.assertEqual(lines(aimer, "active", "imperatif", "present"), ["aime", "aimons", "aimez"])
        self.assertEqual(lines(aimer, "active", "imperatif", "passe"), ["aie aimé", "ayons aimé", "ayez aimé"])
        self.assertEqual(lines(aimer, "active", "participe", "passe"), ["aimé", "aimés", "aimée", "aimées"])
        self.assertEqual(lines(aimer, "active", "gerondif", "passe"), ["en ayant aimé"])
        self.assertEqual(lines(self.conj("habiter"), "active", "indicatif", "present")[0], "j'habite")
        self.assertEqual(lines(self.conj("hâter"), "active", "indicatif", "present")[0], "je hâte")
        self.assertEqual(lines(self.conj("asseoir"), "active", "indicatif", "present")[0], "j'assieds / assois")

    def test_passive_voice(self):
        aimer = self.conj("aimer")
        self.assertEqual([v["id"] for v in aimer["voices"]], ["active", "passive"])
        self.assertEqual(lines(aimer, "passive", "indicatif", "present")[::3], ["je suis aimé", "nous sommes aimés"])
        self.assertEqual(lines(aimer, "passive", "indicatif", "passe-compose")[::3],
                         ["j'ai été aimé", "nous avons été aimés"])
        self.assertEqual(lines(aimer, "passive", "subjonctif", "present")[2], "qu'il soit aimé")
        self.assertEqual(lines(aimer, "passive", "imperatif", "present"), ["sois aimé", "soyons aimés", "soyez aimés"])
        self.assertEqual(lines(aimer, "passive", "infinitif", "passe"), ["avoir été aimé"])
        for verb in ("aller", "pleuvoir", "être", "avoir"):
            self.assertEqual(len(self.conj(verb)["voices"]), 1, verb)

    def test_etre_and_agreement(self):
        aller = self.conj("aller")
        self.assertEqual(aller["aux"], "être")
        self.assertEqual(lines(aller, "active", "indicatif", "passe-compose")[::3], ["je suis allé", "nous sommes allés"])
        self.assertEqual(lines(aller, "active", "imperatif", "passe"), ["sois allé", "soyons allés", "soyez allés"])

    def test_pronominal_verbs(self):
        se_laver = self.conj("se laver")
        self.assertEqual((se_laver["word"], se_laver["aux"], [v["id"] for v in se_laver["voices"]]),
                         ("se laver", "être", ["pronominal"]))
        self.assertEqual(lines(se_laver, "pronominal", "indicatif", "present")[:4],
                         ["je me lave", "tu te laves", "il se lave", "nous nous lavons"])
        self.assertEqual(lines(se_laver, "pronominal", "indicatif", "passe-compose")[1:4],
                         ["tu t'es lavé", "il s'est lavé", "nous nous sommes lavés"])
        self.assertEqual(lines(se_laver, "pronominal", "subjonctif", "present")[0], "que je me lave")
        self.assertEqual(lines(se_laver, "pronominal", "imperatif", "present"), ["lave-toi", "lavons-nous", "lavez-vous"])
        self.assertEqual(lines(se_laver, "pronominal", "infinitif", "passe"), ["s'être lavé"])
        self.assertEqual(lines(se_laver, "pronominal", "gerondif", "present"), ["en se lavant"])
        s_enfuir = self.conj("s'enfuir")
        self.assertEqual(s_enfuir["word"], "s'enfuir")
        self.assertEqual(lines(s_enfuir, "pronominal", "indicatif", "present")[:2], ["je m'enfuis", "tu t'enfuis"])
        self.assertEqual(lines(s_enfuir, "pronominal", "indicatif", "passe-compose")[3], "nous nous sommes enfuis")
        se_hater = self.conj("se hâter")
        self.assertEqual(lines(se_hater, "pronominal", "indicatif", "present")[0], "je me hâte")
        self.assertEqual(lines(se_hater, "pronominal", "infinitif", "present"), ["se hâter"])

    def test_defective_verbs(self):
        pleuvoir = self.conj("pleuvoir")
        self.assertEqual(lines(pleuvoir, "active", "indicatif", "present"), ["il pleut", "ils pleuvent"])
        self.assertEqual(lines(pleuvoir, "active", "indicatif", "passe-compose"), ["il a plu", "ils ont plu"])

    def test_unknown_and_invalid(self):
        with self.assertRaises(lookup.NotFound):
            self.conj("maison")
        with self.assertRaises(lookup.BadRequest):
            self.conj("")

    def test_elision(self):
        self.assertEqual(elide("je", "aime"), "j'aime")
        self.assertEqual(elide("je", "hais", aspirate=True), "je hais")
        self.assertEqual(elide("je", "habite"), "j'habite")
        self.assertEqual(elide("que", "il aime"), "qu'il aime")
        self.assertEqual(elide("que", "nous aimions"), "que nous aimions")
        self.assertEqual(elide("me", "enfuis"), "m'enfuis")
        self.assertEqual(elide("nous", "enfuyons"), "nous enfuyons")


class WithTheWiktionnaire(unittest.TestCase):
    """The auxiliary and the passive voice, from the Wiktionnaire's conjugation tables and tags."""

    def test_auxiliaries_from_the_wiktionnaire(self):
        entries = [
            fr("monter", "verb", "Verbe", [{"glosses": ["Sens inventé."]}],
               forms=[infinitive_past("avoir monté"), infinitive_past("être monté")]),
            fr("bavarder", "verb", "Verbe", [{"glosses": ["Sens inventé."], "tags": ["intransitive"]}],
               forms=[infinitive_past("avoir bavardé")]),
            fr("aimer", "verb", "Verbe", [{"glosses": ["Sens inventé."]}], forms=[infinitive_past("avoir aimé")]),
        ]
        with tempfile.TemporaryDirectory() as folder:
            build_verbiste_into(folder, sample())
            build_wiktionnaire_into(folder, gzip.compress(dump(entries)))
            store = lookup.Store(FakeManager(folder))
            monter = conjugation.conjugate(store, "monter")
            self.assertEqual((monter["aux"], monter["also"], monter["aux_from"]), ("être", "avoir", "wiktionnaire"))
            self.assertEqual(lines(monter, "active", "indicatif", "passe-compose")[0], "je suis monté")
            self.assertEqual(len(monter["voices"]), 2)  # "avoir" with a direct object: "l'escalier a été monté"
            self.assertEqual(len(conjugation.conjugate(store, "bavarder")["voices"]), 1)  # intransitive only
            self.assertEqual(len(conjugation.conjugate(store, "aimer")["voices"]), 2)  # no tag: not a reason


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

    def test_conjugation_route(self):
        answer, body = self.ask("/api/conjugation?w=aimer")
        self.assertEqual((answer.status, json.loads(body)["missing"]), (503, "verbiste"))
        build_verbiste_into(self.manager.folder, sample())
        self.assertEqual(self.json("/api/conjugation?w=aimer")["verb"], "aimer")
        self.assertEqual(self.ask("/api/conjugation?w=maison")[0].status, 404)


class Damaged(unittest.TestCase):
    def test_a_wrong_archive_keeps_no_database(self):
        with tempfile.TemporaryDirectory() as folder:
            for data in (b"not a tarball", tarball({build_verbiste.VERBS: verbs_xml()}),
                         tarball({build_verbiste.VERBS: verbs_xml(), build_verbiste.TEMPLATES: b"<broken"})):
                with self.assertRaises(build.BuildError):
                    build_verbiste_into(folder, data)
                self.assertFalse((Path(folder) / "verbiste.sqlite3").exists())


if __name__ == "__main__":
    unittest.main()
