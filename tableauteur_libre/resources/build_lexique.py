"""Builds Lexique 3.83 (a tab-separated table, one row per form and reading) into lexique.sqlite3.

Tables:
- forms: each row of Lexique: the form, its key (text.plain), lemma, part of speech (cgram), gender, number,
  frequencies per million words in books and in film subtitles, and for a verb its moods and tenses (infover).
- spellings: each distinct key once, with its frequencies summed; deletes: for the close spellings of an unknown
  word (lookup/words.py), each spelling's first PREFIX letters with one letter deleted, and as they are
  (a SymSpell index: the query side deletes up to two).
- words: the base forms the search box suggests, the most frequent in books first.
- homonyms: the spellings that can be read two ways, and the present participles (see `homonyms`).
- adverbs: the adverbs in "-ment" (see `adverbs`).

Lexique writes "oe" for "œ": the forms get their ligature back (text.ligatures).
"""
import csv

from tableauteur_libre.resources.build import BuildError
from tableauteur_libre.text import ligatures, plain

ROWS = 142_694  # rows of Lexique 3.83, for the progress
PREFIX = 7  # letters of a spelling the close-spellings index keeps
COLUMNS = ("ortho", "lemme", "cgram", "genre", "nombre", "freqlivres", "freqfilms2", "infover")

SCHEMA = """
CREATE TABLE forms (form TEXT NOT NULL, key TEXT NOT NULL, lemma TEXT NOT NULL, pos TEXT NOT NULL,
                    gender TEXT, number TEXT, books REAL NOT NULL, films REAL NOT NULL, verb_info TEXT);
CREATE TABLE spellings (id INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, form TEXT NOT NULL,
                        books REAL NOT NULL, films REAL NOT NULL);
CREATE TABLE deletes (key TEXT NOT NULL, id INTEGER NOT NULL, PRIMARY KEY (key, id)) WITHOUT ROWID;
CREATE TABLE words (rank INTEGER PRIMARY KEY, word TEXT NOT NULL, books REAL NOT NULL);
CREATE TABLE homonyms (key TEXT PRIMARY KEY, form TEXT NOT NULL, verbs TEXT NOT NULL, base TEXT,
                       participle INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE adverbs (key TEXT PRIMARY KEY, form TEXT NOT NULL) WITHOUT ROWID;
"""


def spelled(lemma):
    """Lexique's lemma (or form) as it is written, or "" if it is no word to suggest (an abbreviation, a number).
    "mou,mol" -> "mou", "à_tue-tête" -> "à tue-tête"."""
    word = lemma.split(",")[0].replace("_", " ").strip()
    if len(word) < 2 or word.endswith(".") or any(c.isdigit() for c in word):
        return ""
    return ligatures(word)


def deletes(key):
    """The keys a spelling is indexed under: its first PREFIX letters, and those with one letter deleted."""
    start = key[:PREFIX]
    return {start} | {start[:i] + start[i + 1:] for i in range(len(start))}


def number(text):
    try:
        return float(text or 0)
    except ValueError:
        return 0.0


class Rules:
    """What the lists need from the rows, gathered in one pass (one small dict per spelling)."""

    def __init__(self):
        self.lemmas = {}  # base form -> frequency in books, for the suggestions
        self.verbs, self.others = {}, {}  # spelling -> its verbs; -> {base of a noun or adjective: frequency}
        self.participles, self.uses = {}, {}  # spelling -> frequency as a present participle; in all
        self.invariable = set()  # adverbs and prepositions
        self.adverb_uses = {}  # spelling in "-ment" -> frequency as an adverb

    def add(self, form, lemma, pos, books, verb_info):
        if lemma:
            self.lemmas[lemma] = self.lemmas.get(lemma, 0.0) + books
        if not form or not lemma:
            return
        self.uses[form] = self.uses.get(form, 0.0) + books
        if pos in ("VER", "AUX"):
            if lemma != form:  # "savoir", noun and infinitive, is one word to search
                self.verbs.setdefault(form, set()).add(lemma)
                if "par:pre" in verb_info:
                    self.participles[form] = self.participles.get(form, 0.0) + books
        elif pos in ("NOM", "ADJ"):
            bases = self.others.setdefault(form, {})
            bases[lemma] = bases.get(lemma, 0.0) + books
        elif pos in ("ADV", "PRE"):
            self.invariable.add(form)
        if pos == "ADV" and form.endswith("ment"):
            self.adverb_uses[form] = self.adverb_uses.get(form, 0.0) + books

    def words(self):
        """The base forms, the most frequent in books first."""
        return sorted(self.lemmas, key=lambda w: (-self.lemmas[w], w))

    def homonyms(self):
        """(spelling, verbs, base, participle) for the spellings that are a conjugated form of `verbs` and also a
        noun or an adjective, `base` being its base form ("fermée": "fermé"), or else a form of several verbs
        ("suis": no base), or a present participle (no base either). Not "maintenant", an adverb.

        `participle`: it is nothing else, or a present participle in at least half of its uses in books
        ("souriant", but not "étudiant" nor "important")."""
        for form in sorted(self.verbs):
            bases = self.others.get(form, {})
            base = form if form in bases else max(sorted(bases), key=bases.get, default="")
            participle = form in self.participles and form not in self.invariable
            if base or len(self.verbs[form]) > 1 or participle:
                first = participle and (not base or 0 < self.uses[form] <= 2 * self.participles[form])
                yield form, ",".join(sorted(self.verbs[form])), base or None, int(first)

    def adverbs(self):
        """The adverbs in "-ment" in at least half of their uses in books: not "comment", nor "triplement", a noun."""
        return sorted(f for f, n in self.adverb_uses.items() if self.uses.get(f, 0.0) <= 2 * n)


def rows(ctx, path, rules):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        header = next(reader, [])
        try:
            at = [header.index(name) for name in COLUMNS]
        except ValueError:
            raise BuildError("Lexique n'a pas les colonnes attendues : " + ", ".join(header[:12])) from None
        for n, row in enumerate(reader, 1):
            if len(row) < len(header):
                continue
            ortho, lemme, pos, gender, num, books, films, verb_info = (row[i] for i in at)
            form = ligatures(ortho.strip())
            lemma = spelled(lemme)
            rules.add(spelled(ortho), lemma, pos, number(books), verb_info)
            if n % 10_000 == 0:
                ctx.progress(0.3 + 0.4 * min(n / ROWS, 1), "Lecture de Lexique", detail={"done": n, "total": ROWS, "unit": "lignes"})
            if form:
                yield (form, plain(form), lemma or ligatures(lemme.strip()), pos, gender or None, num or None,
                       number(books), number(films), verb_info or None)


def build(ctx):
    path = ctx.fetch(ctx.resource.files[0], span=(0.0, 0.3))
    db = ctx.db
    db.executescript(SCHEMA)
    rules = Rules()
    count = ctx.insert("INSERT INTO forms VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", rows(ctx, path, rules))
    if not count:
        raise BuildError("Lexique ne contient aucune forme : le fichier est-il complet ?")
    ctx.progress(0.7, "Listes de mots")
    ctx.insert("INSERT INTO words VALUES (?, ?, ?)",
               ((rank, word, rules.lemmas[word]) for rank, word in enumerate(rules.words(), 1)))
    ctx.insert("INSERT INTO homonyms VALUES (?, ?, ?, ?, ?)",
               ((plain(form), form, verbs, base, first) for form, verbs, base, first in rules.homonyms()))
    ctx.insert("INSERT OR IGNORE INTO adverbs VALUES (?, ?)", ((plain(form), form) for form in rules.adverbs()))
    db.execute("CREATE INDEX forms_key ON forms (key)")
    db.execute("CREATE INDEX forms_lemma ON forms (lemma)")
    ctx.progress(0.75, "Index de l'orthographe")
    db.execute("INSERT INTO spellings (key, form, books, films) "
               "SELECT key, min(form), sum(books), sum(films) FROM forms GROUP BY key ORDER BY key")
    total = db.execute("SELECT count(*) FROM spellings").fetchone()[0]

    def keys():
        for n, (sid, key) in enumerate(db.execute("SELECT id, key FROM spellings").fetchall(), 1):
            if n % 20_000 == 0:
                ctx.progress(0.75 + 0.2 * n / total, "Index de l'orthographe", detail={"done": n, "total": total, "unit": "mots"})
            for k in deletes(key):
                yield k, sid
    ctx.insert("INSERT OR IGNORE INTO deletes VALUES (?, ?)", keys())
    return {"forms": count}
