"""A verb's conjugation (GET /api/conjugation?w=), for the Conjugaison panel.

Verbiste gives the simple tenses. The compound tenses, the passive voice and the pronominal verbs ("se lever")
are built here: the auxiliary's simple tense, then the past participle, agreed with the subject when the auxiliary
is être ("nous sommes allés"). Subject and reflexive pronouns are elided before a vowel or a mute h ("j'aime",
"je m'enfuis", "qu'il"), not before an aspirate h ("je hais", "je me hâte").

The auxiliary of a verb comes from the Wiktionnaire when it is installed (its conjugation tables), else from the
short lists below; a pronominal verb always takes être. The passive voice is offered for a verb conjugated with
avoir that has every person (not "il pleut"), unless the Wiktionnaire calls it intransitive only: it does not tag
every transitive verb ("aimer" has no tag), so its silence says nothing.
"""
import json
import zlib

from tableauteur_libre.config import WORD_MAX
from tableauteur_libre.lookup import BadRequest, NotFound
from tableauteur_libre.text import clean, plain, split_pronoun

# Verbs conjugated with être, and verbs conjugated with either (être when intransitive: "je suis monté", avoir
# with a direct object: "j'ai monté l'escalier"). Grammar common to every French grammar book.
ETRE = {
    "aller", "arriver", "décéder", "devenir", "entrer", "mourir", "naître", "partir", "rester", "tomber", "venir",
    "advenir", "intervenir", "parvenir", "provenir", "redevenir", "revenir", "survenir", "repartir", "retomber",
    "renaître", "échoir", "éclore",
}
BOTH = {
    "monter", "descendre", "passer", "rentrer", "retourner", "sortir", "remonter", "redescendre", "repasser",
    "ressortir", "demeurer", "apparaître", "accourir",
}

SUBJECTS = ("je", "tu", "il", "nous", "vous", "ils")
REFLEXIVE = ("me", "te", "se", "nous", "vous", "se")
IMPERATIVE_PERSONS = (1, 3, 4)  # tu, nous, vous
IMPERATIVE_REFLEXIVE = ("toi", "nous", "vous")
VOWELS = set("aeiouyàâäéèêëîïôöùûüœæ")

# mood -> [(tense id, label, Verbiste's mood, Verbiste's tense)] for the simple tenses, then the compound ones
# with the simple tense of the auxiliary they are made of.
SIMPLE = {
    "indicatif": [("present", "Présent", "indicative", "present"), ("imparfait", "Imparfait", "indicative", "imperfect"),
                  ("passe-simple", "Passé simple", "indicative", "simple-past"),
                  ("futur", "Futur simple", "indicative", "future")],
    "subjonctif": [("present", "Présent", "subjunctive", "present"),
                   ("imparfait", "Imparfait", "subjunctive", "imperfect")],
    "conditionnel": [("present", "Présent", "conditional", "present")],
    "imperatif": [("present", "Présent", "imperative", "imperative-present")],
}
COMPOUND = {
    "indicatif": [("passe-compose", "Passé composé", "present"), ("plus-que-parfait", "Plus-que-parfait", "imparfait"),
                  ("passe-anterieur", "Passé antérieur", "passe-simple"),
                  ("futur-anterieur", "Futur antérieur", "futur")],
    "subjonctif": [("passe", "Passé", "present"), ("plus-que-parfait", "Plus-que-parfait", "imparfait")],
    "conditionnel": [("passe", "Passé", "present")],
    "imperatif": [("passe", "Passé", "present")],
}
MOODS = [("indicatif", "Indicatif"), ("subjonctif", "Subjonctif"), ("conditionnel", "Conditionnel"),
         ("imperatif", "Impératif")]


def starts_with_vowel(word, aspirate=False):
    first = word[:1].lower()
    return first in VOWELS or (first == "h" and not aspirate)


def elide(word, before, aspirate=False):
    """"je" + "aime" -> "j'aime"; "me" + "enfuis" -> "m'enfuis"; others joined by a space."""
    if word in ("je", "me", "te", "se", "que", "de") and starts_with_vowel(before, aspirate):
        return word[:-1] + "'" + before
    return f"{word} {before}"


class Verb:
    """One verb's forms: its template expanded, with the auxiliaries' forms for the compound tenses."""

    def __init__(self, infinitive, template, data, aspirate):
        self.infinitive = infinitive
        self.aspirate = aspirate
        stem_end = template.split(":", 1)[1] if ":" in template else ""
        self.stem = infinitive[:len(infinitive) - len(stem_end)] if stem_end else infinitive
        self.data = data

    def forms(self, mood, tense):
        """[[forms of each person]], an empty list for a person the verb does not have."""
        return [[self.stem + ending for ending in person] for person in self.data.get(mood, {}).get(tense, [])]

    def one(self, mood, tense, person=0):
        persons = self.forms(mood, tense)
        return persons[person][0] if person < len(persons) and persons[person] else ""

    @property
    def participles(self):
        """Past participle: masculine singular, masculine plural, feminine singular, feminine plural. Verbiste
        gives only the first for a participle it holds invariable ("fui"), which agrees all the same with être:
        "ils se sont enfuis"."""
        found = ([p[0] if p else "" for p in self.forms("participle", "past-participle")] + [""] * 4)[:4]
        first = found[0]
        if first and not found[1]:
            found[1] = first if first[-1] in "sx" else first + "s"
        if first and not found[2]:
            found[2] = first + "e"
        if first and not found[3]:
            found[3] = first + "es"
        return found


def load_verb(db, word):
    row = db.execute("SELECT verb, template, aspirate_h FROM verbs WHERE key = ?", (plain(word),)).fetchone()
    if not row:
        return None
    data = db.execute("SELECT data FROM templates WHERE name = ?", (row[1],)).fetchone()
    return Verb(row[0], row[1], json.loads(data[0]), bool(row[2])) if data else None


def wiktionnaire_facts(store, verb):
    """(auxiliaries, intransitive only) from the Wiktionnaire: ({"avoir"}, False), or (None, False) without it."""
    if not store.has("wiktionnaire"):
        return None, False
    with store.open("wiktionnaire") as db:
        row = db.execute("SELECT aux FROM auxiliaries WHERE key = ?", (plain(verb).lower(),)).fetchone()
        tags = set()
        for (blob,) in db.execute("SELECT data FROM entries WHERE key = ? AND pos = 'verb'", (plain(verb).lower(),)):
            entry = json.loads(zlib.decompress(blob).decode("utf-8"))
            tags.update(entry.get("tags", ()))
            for sense in entry.get("senses", ()):
                tags.update(sense.get("tags", ()))
    return (set(row[0].split()) if row else None), ("intransitive" in tags and "transitive" not in tags)


def auxiliary(verb, pronominal, known):
    """(auxiliary, the other one it also takes or None, where it comes from)."""
    if pronominal:
        return "être", None, "pronominal"
    if verb in ("avoir", "être"):
        return "avoir", None, "liste"
    if known:
        if known == {"avoir", "être"}:
            return "être" if verb in ETRE | BOTH else "avoir", ("avoir" if verb in ETRE | BOTH else "être"), "wiktionnaire"
        return next(iter(known)), None, "wiktionnaire"
    if verb in BOTH:
        return "être", "avoir", "liste"
    return ("être" if verb in ETRE else "avoir"), None, "liste"


class Builder:
    """The lines of each tense for one voice: active, passive, or pronominal."""

    def __init__(self, verb, avoir, etre, voice, aux):
        self.verb, self.avoir, self.etre = verb, avoir, etre
        self.voice = voice  # "active", "passive", "pronominal"
        self.aux = avoir if aux == "avoir" else etre
        self.agrees = aux == "être"
        self.exists = [bool(p) for p in verb.forms("indicative", "present")] or [True] * 6

    def participle(self, person, agree):
        pp = self.verb.participles
        if not agree:
            return pp[0]
        return pp[1] if person >= 3 else pp[0]

    def line(self, person, forms, subjunctive=False, aspirate_of=None):
        """The line of a person: subject (with "que"), reflexive pronoun, forms; elided where they must be."""
        text = " / ".join(forms)
        aspirate = self.verb.aspirate if aspirate_of is None else aspirate_of
        if self.voice == "pronominal":
            text = elide(REFLEXIVE[person], text, aspirate)
            aspirate = False
        subject = elide(SUBJECTS[person], text, aspirate)
        return elide("que", subject) if subjunctive else subject

    def simple(self, mood, tense, subjunctive):
        """Rows of a simple tense: [{person, text, forms}]."""
        rows = []
        if self.voice == "passive":
            for person, forms in enumerate(self.etre.forms(mood, tense)):
                if forms and self.exists[person]:
                    words = [f"{f} {self.participle(person, True)}" for f in forms]
                    rows.append({"person": person, "text": self.line(person, words, subjunctive, False), "forms": words})
            return rows
        for person, forms in enumerate(self.verb.forms(mood, tense)):
            if forms:
                rows.append({"person": person, "text": self.line(person, forms, subjunctive), "forms": forms})
        return rows

    def compound(self, mood, tense, subjunctive):
        """Rows of a compound tense: the auxiliary's simple tense, then the past participle (and "été" in the
        passive: "j'ai été aimé"). None without a past participle."""
        rows = []
        if not self.verb.participles[0]:
            return rows
        aux = self.avoir if self.voice == "passive" else self.aux
        for person, forms in enumerate(aux.forms(mood, tense)):
            if not forms or not self.exists[person]:
                continue
            if self.voice == "passive":
                rest = f"été {self.participle(person, True)}"
            else:
                rest = self.participle(person, self.agrees)
            words = [f"{f} {rest}" for f in forms]
            rows.append({"person": person, "text": self.line(person, words, subjunctive, False), "forms": words})
        return rows

    def imperative(self, compound):
        rows = []
        if compound:
            if self.voice == "pronominal" or not self.verb.participles[0]:
                return rows
            source = self.avoir if self.voice == "passive" else self.aux
        else:
            source = self.etre if self.voice == "passive" else self.verb
        for i, forms in enumerate(source.forms("imperative", "imperative-present")):
            person = IMPERATIVE_PERSONS[i] if i < len(IMPERATIVE_PERSONS) else i
            if not forms or not self.exists[person]:
                continue
            if self.voice == "passive":
                rest = f"été {self.participle(person, True)}" if compound else self.participle(person, True)
                words = [f"{f} {rest}" for f in forms]
            elif compound:
                words = [f"{f} {self.participle(person, self.agrees)}" for f in forms]
            elif self.voice == "pronominal":
                words = [f"{f}-{IMPERATIVE_REFLEXIVE[i]}" for f in forms]
            else:
                words = list(forms)
            rows.append({"person": person, "text": " / ".join(words), "forms": words})
        return rows

    def impersonal(self):
        """Infinitive, participle and gerund: [(mood id, label, [tense])]."""
        verb, pp = self.verb, self.verb.participles
        present = verb.one("participle", "present-participle")
        def reflexive(text, aspirate=False):  # "se lever", "s'enfuir", "se hâter"; "s'être levé"
            return elide("se", text, aspirate) if self.voice == "pronominal" else text
        aux_inf = "avoir" if self.aux is self.avoir else "être"
        aux_pres = "ayant" if self.aux is self.avoir else "étant"
        if self.voice == "passive":
            inf_present, inf_past = f"être {pp[0]}", f"avoir été {pp[0]}"
            part_present, part_past = f"étant {pp[0]}", f"ayant été {pp[0]}"
        else:
            inf_present = reflexive(verb.infinitive, verb.aspirate)
            inf_past = reflexive(f"{aux_inf} {pp[0]}")
            part_present = reflexive(present, verb.aspirate) if present else ""
            part_past = reflexive(f"{aux_pres} {pp[0]}")
        if not pp[0]:
            inf_past = part_past = ""
        gerund_present = f"en {part_present}" if part_present else ""
        gerund_past = f"en {part_past}" if part_past else ""
        participles = [p for p in dict.fromkeys(pp) if p]

        def tense(tid, label, texts, compound=False):
            texts = [t for t in texts if t]
            return {"id": tid, "label": label, "compound": compound,
                    "rows": [{"person": None, "text": t, "forms": [t]} for t in texts]}
        return [
            ("infinitif", "Infinitif", [tense("present", "Présent", [inf_present]),
                                        tense("passe", "Passé", [inf_past], True)]),
            ("participe", "Participe", [tense("present", "Présent", [part_present]),
                                        tense("passe", "Passé", participles),
                                        tense("passe-compose", "Passé composé", [part_past], True)]),
            ("gerondif", "Gérondif", [tense("present", "Présent", [gerund_present]),
                                      tense("passe", "Passé", [gerund_past], True)]),
        ]

    def moods(self):
        out = []
        for mid, label in MOODS:
            subjunctive = mid == "subjonctif"
            tenses = []
            for tid, tlabel, vmood, vtense in SIMPLE[mid]:
                rows = self.imperative(False) if mid == "imperatif" else self.simple(vmood, vtense, subjunctive)
                tenses.append({"id": tid, "label": tlabel, "compound": False, "rows": rows})
            for tid, tlabel, base in COMPOUND[mid]:
                _, _, vmood, vtense = next(t for t in SIMPLE[mid] if t[0] == base)
                rows = self.imperative(True) if mid == "imperatif" else self.compound(vmood, vtense, subjunctive)
                tenses.append({"id": tid, "label": tlabel, "compound": True, "rows": rows})
            out.append({"id": mid, "label": label, "tenses": [t for t in tenses if t["rows"]]})
        for mid, label, tenses in self.impersonal():
            out.append({"id": mid, "label": label, "tenses": [t for t in tenses if t["rows"]]})
        return [m for m in out if m["tenses"]]


VOICE_LABELS = {"active": "Voix active", "passive": "Voix passive", "pronominal": "Forme pronominale"}


def conjugate(store, raw):
    word = clean(raw)
    if not word or len(word) > WORD_MAX:
        raise BadRequest("Mot invalide")
    pronoun, bare = split_pronoun(word)
    with store.open("verbiste") as db:
        verb = load_verb(db, bare)
        avoir, etre = load_verb(db, "avoir"), load_verb(db, "être")
    if verb is None or avoir is None or etre is None:
        raise NotFound(word)
    known, intransitive = wiktionnaire_facts(store, verb.infinitive)
    pronominal = bool(pronoun)
    aux, other, origin = auxiliary(verb.infinitive, pronominal, known)
    voices = []
    if pronominal:
        voices.append(("pronominal", Builder(verb, avoir, etre, "pronominal", "être")))
    else:
        voices.append(("active", Builder(verb, avoir, etre, "active", aux)))
        every_person = all(verb.forms("indicative", "present")[:6])  # not "il pleut", "il faut"
        passive = (verb.infinitive not in ("avoir", "être") and bool(verb.participles[0]) and every_person
                   and "avoir" in (aux, other) and not intransitive)
        if passive:
            voices.append(("passive", Builder(verb, avoir, etre, "passive", "être")))
    shown = elide("se", verb.infinitive, verb.aspirate) if pronominal else verb.infinitive
    return {
        "verb": verb.infinitive, "word": shown, "pronominal": pronominal, "aspirate_h": verb.aspirate,
        "aux": aux, "also": other, "aux_from": origin,
        "voices": [{"id": vid, "label": VOICE_LABELS[vid], "moods": b.moods()} for vid, b in voices],
    }


def conjugation_query(store, query):
    return conjugate(store, query.get("w", [""])[0])
