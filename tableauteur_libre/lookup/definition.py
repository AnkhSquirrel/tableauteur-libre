"""The Wiktionnaire's entries for a word (GET /api/definition?w=), as the Définition panel draws them.

A word that is only a form of others ("maisons", "prit") gets those lines ("Pluriel de maison."), then the
entries of the words it is a form of. "se lever" falls back on "lever" when the Wiktionnaire has no entry for the
pronominal verb itself.
"""
import json
import urllib.parse
import zlib

from tableauteur_libre.config import WORD_MAX
from tableauteur_libre.lookup import BadRequest, NotFound
from tableauteur_libre.lookup.labels import ENTRY_TAGS, TAGS, label_list
from tableauteur_libre.resources.build_wiktionnaire import key_of
from tableauteur_libre.text import clean, split_pronoun

LEMMAS_MAX = 3  # words a form leads to, at most


def page_url(word):
    """The word's page on the Wiktionnaire, at its French section: the ↗ link and the credit CC BY-SA asks for."""
    return "https://fr.wiktionary.org/wiki/" + urllib.parse.quote(word.replace(" ", "_")) + "#Fran%C3%A7ais"


def load(blob):
    return json.loads(zlib.decompress(blob).decode("utf-8"))


def rows_for(db, word):
    """(the entries written as `word`, those written otherwise with its key: "Paris" for "paris"), with senses."""
    rows = db.execute("SELECT word, data FROM entries WHERE key = ? ORDER BY id", (key_of(word),)).fetchall()
    entries = [(w, load(data)) for w, data in rows]
    entries = [(w, e) for w, e in entries if e.get("senses")]
    return [e for w, e in entries if w == word], [e for w, e in entries if w != word]


def forms_for(db, word):
    """The lines that make `word` a form of others: [{form, gloss, lemma}], each lemma once."""
    out, seen = [], set()
    for form, gloss, lemma in db.execute(
            "SELECT form, gloss, lemma FROM inflections WHERE key = ? ORDER BY rowid", (key_of(word),)):
        if (gloss, lemma) not in seen:
            seen.add((gloss, lemma))
            out.append({"form": form, "gloss": gloss, "lemma": lemma})
    return out


def whole_words(text, bold):
    """The bold spans that start and end on a word's edge. wiktextract finds the words in bold by searching the
    example for them, so a short one ("a" in "la gendarmerie a pris") marks every "a" of the sentence too."""
    def edge(i):
        return i <= 0 or i >= len(text) or not (text[i - 1].isalnum() and text[i].isalnum())
    return [[a, b] for a, b in bold if 0 <= a < b <= len(text) and edge(a) and edge(b)]


def shown_example(ex):
    if not ex.get("bold"):
        return ex
    return {**ex, "bold": whole_words(ex.get("text", ""), ex["bold"])}


def shown_sense(sense):
    glosses = sense.get("glosses") or [""]
    out = {"gloss": glosses[-1], "depth": len(glosses) - 1,
           "labels": label_list(sense.get("tags", ()), sense.get("topics", ()), sense.get("raw_tags", ()))}
    if sense.get("examples"):
        out["examples"] = [shown_example(ex) for ex in sense["examples"]]
    if sense.get("note"):
        out["note"] = sense["note"]
    return out


def distinct_ipa(ipa):
    """The pronunciations once each: "\\pʁɑ̃dʁ\\" and "[pʁɑ̃dʁ]" are one."""
    out, seen = [], set()
    for text in ipa:
        bare = text.strip("\\/[] ")
        if bare and bare not in seen:
            seen.add(bare)
            out.append(text)
    return out


def shown_entry(data):
    tags = [TAGS[t] for t in data.get("tags", ()) if t in ENTRY_TAGS and t in TAGS]
    return {"word": data["word"], "pos": data["pos"], "title": data["title"], "tags": tags,
            "ipa": distinct_ipa(data.get("ipa", [])), "senses": [shown_sense(s) for s in data.get("senses", ())],
            "notes": data.get("notes", [])}


def definition(db, word):
    """{word, url, forms, entries}; raises NotFound.

    The entries written as the word come first; a word that has none, only forms ("maisons"), gets the entries of
    the words it is a form of; a pronominal verb, the verb's entries after its own ("se lever", then "lever", whose
    entry holds most pronominal senses). The entries written with other capitals come last ("Maisons")."""
    own, others = rows_for(db, word)
    forms = forms_for(db, word)
    shown = word
    pronoun, bare = split_pronoun(word)
    if pronoun:
        verb_own, verb_others = rows_for(db, bare)
        if not own and not forms:
            shown, forms = bare, forms_for(db, bare)
        own, others = own + verb_own, others + verb_others
    if not own:
        lemmas = list(dict.fromkeys(f["lemma"] for f in forms))[:LEMMAS_MAX]
        for lemma in lemmas:
            own += rows_for(db, lemma)[0]
    entries = own + [e for e in others if e not in own]
    if not entries and not forms:
        raise NotFound(word)
    return {"word": shown, "url": page_url(shown), "forms": forms, "entries": [shown_entry(e) for e in entries]}


def definition_query(store, query):
    word = clean(query.get("w", [""])[0])
    if not word or len(word) > WORD_MAX:
        raise BadRequest("Mot invalide")
    with store.open("wiktionnaire") as db:
        return definition(db, word)


def headwords(store, word):
    """For a word Lexique does not know ("pomme de terre"): [(word, pos)] of the Wiktionnaire's entries, then of
    the words it is a form of; [] without the Wiktionnaire."""
    if not store.has("wiktionnaire"):
        return []
    with store.open("wiktionnaire") as db:
        found = db.execute("SELECT word, pos FROM entries WHERE key = ? ORDER BY id", (key_of(word),)).fetchall()
        if found:
            return found
        return db.execute("SELECT lemma, pos FROM inflections WHERE key = ? ORDER BY rowid",
                          (key_of(word),)).fetchall()
