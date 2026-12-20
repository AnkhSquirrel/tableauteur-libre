"""Builds the French Wiktionary, as wiktextract extracts it (kaikki.org, one JSON object per line, gzipped, every
language of the French edition), into wiktionnaire.sqlite3. The file is read as a stream: one line at a time.

Only French entries are kept (lang_code "fr"), without their translations, categories, audio, anagrams or
conjugation tables. Tables:
- entries: one row per entry (a word and one part of speech), its key (text.plain, lower case), and the entry as
  compressed JSON: part of speech, gender and other tags, IPA, senses (glosses, labels, examples with their
  reference), notes, etymology, derived and related words, paronyms, and for nouns and adjectives their forms.
- inflections: the entries that are only a form of another word ("Pluriel de maison"), one short row each.
- links: synonyms and antonyms, with the sense they belong to (Synonymes).
- auxiliaries: the auxiliary of each verb, read from its compound forms ("avoir pris", "être allé").
- quotes: the quotations (the examples with a reference), indexed for Exemples (FTS5, else FTS4, accents count),
  each once (one under two entries, or with other punctuation, is the same: the same words), except those whose
  reference says they come from a translation; quote_refs: for each, the entry it illustrates, its reference and
  the year read from it, if any. The senses keep all their examples, those from translations too.
"""
import gzip
import hashlib
import json
import re
import zlib
from datetime import date

from tableauteur_libre.resources.build import BuildError, create_index, fts_kind, last_modified, optimize_index
from tableauteur_libre.text import plain

FRENCH = b'"lang_code": "fr"'  # every French entry's line has it; most others do not (checked after parsing)
DOWNLOAD = (0.0, 0.5)  # part of the progress for the download, then the reading
BATCH = 2000

SCHEMA = """
CREATE TABLE entries (id INTEGER PRIMARY KEY, key TEXT NOT NULL, word TEXT NOT NULL, pos TEXT NOT NULL,
                      data BLOB NOT NULL);
CREATE TABLE inflections (key TEXT NOT NULL, form TEXT NOT NULL, pos TEXT NOT NULL, lemma TEXT NOT NULL,
                          gloss TEXT NOT NULL);
CREATE TABLE links (key TEXT NOT NULL, word TEXT NOT NULL, kind TEXT NOT NULL, sense TEXT, sense_index INTEGER,
                    labels TEXT);
CREATE TABLE auxiliaries (key TEXT PRIMARY KEY, verb TEXT NOT NULL, aux TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE quote_refs (id INTEGER PRIMARY KEY, word TEXT NOT NULL, ref TEXT NOT NULL, year INTEGER);
"""
INDEXES = """
CREATE INDEX entries_key ON entries (key);
CREATE INDEX inflections_key ON inflections (key);
CREATE INDEX links_key ON links (key);
"""

LIST_FIELDS = ("derived", "related", "paronyms")
FORMS_MAX = 12  # forms kept for a noun or an adjective (plural, feminine…)
_WORDS = re.compile(r"\w+")
_YEAR = re.compile(r"(?<!\d)(1\d{3}|20\d{2})(?!\d)")
_NOT_YEAR = re.compile(r"(?:\bp\.|\bpp\.|\bpages?|n°|\bno\.?|\btome|\bvol\.?)\s*$|ISBN[\d\s-]*$", re.I)
# A reference to a translation: "traduit de l'anglais par…", "trad. Loreau", "traduction d'Odette Guitard", "texte
# établi et traduit", the older "traduicts", "translated", "adapté de l'américain par…". Not the words that only
# begin alike ("tradition", "traduire", "traductologie"). A work about translation ("Quatre essais sur la
# traduction") is left out too: that costs a few quotations, never shows a translation.
_TRANSLATED = re.compile(
    r"\b(?:trad\.?(?!\w)|tradu(?:it|ite|its|ites|ict|icts|yct|ction|ctions|cteur|cteurs|ctrice|ctrices|isant)\b"
    r"|translat\w*|adapt[ée]e?s? de l['’](?:anglais|américain|allemand|russe|italien|espagnol))", re.I)


def key_of(word):
    """The key an entry is found by: "Cœur", "coeur" and "cœur" are one."""
    return plain(word).lower()


def words_of(items):
    return [i["word"] for i in items or () if isinstance(i, dict) and i.get("word")]


def label_fields(item):
    """The labels of a sense or a linked word, as wiktextract gives them (translated when shown)."""
    out = {k: item[k] for k in ("tags", "topics", "raw_tags") if item.get(k)}
    return out


def sense_of(sense):
    glosses = [g for g in sense.get("glosses") or () if g]
    examples = []
    for ex in sense.get("examples") or ():
        if not ex.get("text"):
            continue
        kept = {"text": ex["text"]}
        if ex.get("bold_text_offsets"):
            kept["bold"] = ex["bold_text_offsets"]
        if ex.get("ref"):
            kept["ref"] = ex["ref"]
        if ex.get("translation"):  # an example in old French, with its modern version
            kept["translation"] = ex["translation"]
        examples.append(kept)
    if not glosses and not examples:
        return None
    out = {"glosses": glosses, **label_fields(sense)}
    if examples:
        out["examples"] = examples
    if sense.get("note"):
        out["note"] = sense["note"]
    return out


def year_of(ref):
    """The year a reference gives: the last one in it, not a page or an issue number ("…, 1862" -> 1862)."""
    found = [int(m.group(1)) for m in _YEAR.finditer(ref)
             if not _NOT_YEAR.search(ref[max(0, m.start() - 24):m.start()])]
    found = [y for y in found if y <= date.today().year]
    return found[-1] if found else None


def translated(ref):
    """Whether a quotation's reference says it comes from a translation."""
    return bool(_TRANSLATED.search(ref))


def quotations(entry):
    """(text, ref) of each quotation of an entry: an example with its reference, not one in old French."""
    for sense in entry.get("senses") or ():
        for ex in sense.get("examples") or ():
            text, ref = (ex.get("text") or "").strip(), (ex.get("ref") or "").strip()
            if text and ref and not ex.get("translation"):
                yield text, ref


def is_inflection(entry):
    senses = entry.get("senses") or ()
    return bool(senses) and all(s.get("form_of") or s.get("alt_of") for s in senses)


def inflection_rows(entry, key):
    """("maisons" -> "maison", "Pluriel de maison.") for an entry that is only a form of other words."""
    rows, seen = [], set()
    for sense in entry["senses"]:
        gloss = (sense.get("glosses") or [""])[-1]
        for target in words_of(sense.get("form_of")) + words_of(sense.get("alt_of")):
            if key_of(target) != key and target not in seen:  # a typographic variant of itself
                seen.add(target)
                rows.append((key, entry["word"], entry.get("pos") or "", target, gloss))
    return rows


def entry_data(entry):
    """What the panels show of an entry, without what Tableauteur Libre does not use."""
    data = {"word": entry["word"], "pos": entry.get("pos") or "", "title": entry.get("pos_title") or ""}
    if entry.get("tags"):
        data["tags"] = entry["tags"]
    ipa = []
    for sound in entry.get("sounds") or ():
        if sound.get("ipa") and sound["ipa"] not in ipa:
            ipa.append(sound["ipa"])
    if ipa:
        data["ipa"] = ipa[:4]
    senses = [s for s in map(sense_of, entry.get("senses") or ()) if s]
    if senses:
        data["senses"] = senses
    for field in ("etymology_texts", "notes"):
        if entry.get(field):
            data[field] = [t for t in entry[field] if t]
    for field in LIST_FIELDS:
        words = words_of(entry.get(field))
        if words:
            data[field] = words
    if entry.get("pos") != "verb":
        forms = [{"form": f["form"], "tags": f.get("tags", [])} for f in entry.get("forms") or ()
                 if f.get("form") and f.get("form") != entry["word"]]
        if forms:
            data["forms"] = forms[:FORMS_MAX]
    return data


def link_rows(entry, key):
    for field, kind in (("synonyms", "syn"), ("antonyms", "ant")):
        for item in entry.get(field) or ():
            if not isinstance(item, dict) or not item.get("word"):
                continue
            labels = label_fields(item)
            yield (key, item["word"], kind, item.get("sense"), item.get("sense_index"),
                   json.dumps(labels, ensure_ascii=False) if labels else None)


def auxiliaries_of(entry):
    """The auxiliaries of a verb, from its compound infinitive: "avoir pris" -> {"avoir"}; "s'être levé" -> the
    pronominal verb, whose auxiliary is always être, says nothing."""
    found = set()
    for form in entry.get("forms") or ():
        tags = form.get("tags") or ()
        if "infinitive" in tags and "past" in tags and form.get("form"):
            first = form["form"].split(" ")[0]
            if first in ("avoir", "être"):
                found.add(first)
    return found


class Batches:
    """Rows waiting to be written, one list per statement, sent in batches."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.rows = {}

    def add(self, sql, row):
        rows = self.rows.setdefault(sql, [])
        rows.append(row)
        if len(rows) >= BATCH:
            self.flush(sql)

    def flush(self, sql=None):
        for statement in [sql] if sql else list(self.rows):
            self.ctx.check()
            self.ctx.db.executemany(statement, self.rows.get(statement, []))
            self.rows[statement] = []


def build(ctx):
    db = ctx.db
    db.executescript(SCHEMA)
    fts = fts_kind()
    create_index(db, fts, "quotes")
    file = ctx.resource.files[0]
    path = ctx.fetch(file, span=DOWNLOAD, step="Téléchargement du Wiktionnaire")
    total = path.stat().st_size
    batches = Batches(ctx)
    auxiliaries = {}  # key -> (verb, {auxiliaries})
    counts = {"entries": 0, "inflections": 0, "links": 0, "quotes": 0, "translated": 0}
    seen = set()  # the quotations already kept: one quoted under several entries is shown once
    step = "Lecture des entrées en français"
    with open(path, "rb") as raw, gzip.GzipFile(fileobj=raw) as lines:
        try:
            for n, line in enumerate(lines, 1):
                if n % 20_000 == 0:
                    share = raw.tell() / total if total else 0.0
                    ctx.progress(DOWNLOAD[1] + (0.95 - DOWNLOAD[1]) * share, step,
                                 detail={"done": counts["entries"], "unit": "entrées"})
                if FRENCH not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if entry.get("lang_code") != "fr" or not entry.get("word"):
                    continue
                key = key_of(entry["word"])
                if is_inflection(entry):
                    for row in inflection_rows(entry, key):
                        batches.add("INSERT INTO inflections VALUES (?, ?, ?, ?, ?)", row)
                        counts["inflections"] += 1
                    continue
                data = json.dumps(entry_data(entry), ensure_ascii=False, separators=(",", ":"))
                batches.add("INSERT INTO entries (key, word, pos, data) VALUES (?, ?, ?, ?)",
                            (key, entry["word"], entry.get("pos") or "", zlib.compress(data.encode("utf-8"), 6)))
                counts["entries"] += 1
                for row in link_rows(entry, key):
                    batches.add("INSERT INTO links VALUES (?, ?, ?, ?, ?, ?)", row)
                    counts["links"] += 1
                for text, ref in quotations(entry):
                    digest = hashlib.blake2b(" ".join(_WORDS.findall(plain(text).lower())).encode("utf-8"),
                                             digest_size=8).digest()
                    if digest in seen:
                        continue
                    seen.add(digest)
                    if translated(ref):  # Exemples shows texts first written in French
                        counts["translated"] += 1
                        continue
                    counts["quotes"] += 1
                    batches.add("INSERT INTO quotes (rowid, text) VALUES (?, ?)", (counts["quotes"], text))
                    batches.add("INSERT INTO quote_refs VALUES (?, ?, ?, ?)",
                                (counts["quotes"], entry["word"], ref, year_of(ref)))
                if entry.get("pos") == "verb":
                    aux = auxiliaries_of(entry)
                    if aux:
                        verb, known = auxiliaries.setdefault(key, (entry["word"], set()))
                        known.update(aux)
        except (OSError, EOFError, zlib.error) as err:  # a damaged file: checked by size only, it may be
            raise BuildError(f"Fichier du Wiktionnaire illisible ({err}) : relancez l'installation.") from err
    batches.flush()
    if not counts["entries"]:
        raise BuildError("Aucune entrée en français dans le fichier du Wiktionnaire.")
    ctx.progress(0.95, "Index")
    db.executemany("INSERT INTO auxiliaries VALUES (?, ?, ?)",
                   [(k, verb, " ".join(sorted(aux))) for k, (verb, aux) in auxiliaries.items()])
    db.executescript(INDEXES)
    optimize_index(db, fts, "quotes")
    ctx.done_with(path)
    return {**counts, "fts": fts, "version": last_modified(ctx.files.get(file.name, {}))}
