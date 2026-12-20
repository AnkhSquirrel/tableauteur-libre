"""Builds the French books of Project Gutenberg into gutenberg.sqlite3: their sentences, indexed for Exemples, and
the frequency of each word, for the words found near another (Autour du mot).

1. The catalog (pg_catalog.csv, a feed made for automated use) chooses the books: French texts all of whose
   people died at least 71 years ago, or 101 for the authors "morts pour la France" (the public domain in France);
   a person with no known death year leaves the book out. Those who add no text to a plain-text file (illustrators, composers…)
   do not count; a translator leaves the book out, as do the subjects "Translations into …", erotic literature,
   dictionaries, glossaries, vocabularies, Bibles and sacred texts. "Romans": novels and short stories, by the
   catalog's bookshelves and subjects. The catalog's order (Text#) decides which come first under `max_books`.
2. Each text comes from Project Gutenberg's mirror, as the plain UTF-8 file whose address the catalog number gives
   (cache/epub/<n>/pg<n>.txt), one every two seconds (the resource's interval), compressed by the server. A book
   already downloaded by an earlier attempt is not fetched again (the texts are deleted with the other downloads
   once the build has succeeded). A book that fails is skipped; several in a row stop the job, to be resumed.
3. Its text, without Project Gutenberg's header and licence, is cut into paragraphs, then sentences; headings,
   tables of contents and notes of the transcribers are left out, and "--" becomes a dash. A text without accents
   (lost, or garbled by a wrong encoding) is left out.

Tables:
- books: id (Text#), title, authors (as shown), dates (the authors' years), issued, romans (0/1), sentences.
- sentences: an FTS5 table (FTS4 if this SQLite lacks FTS5) with `remove_diacritics 0`, so that "été" and "ete"
  differ; the rowid is book << 20 | n, so it says its book.
- freq: how many times each word of Lexique appears (key as text.plain, lower case); meta "tokens" the words in all.
"""
import csv
import gzip
import re
import sqlite3
import unicodedata
from datetime import date

from tableauteur_libre.resources.build import BuildError
from tableauteur_libre.resources.catalog import File
from tableauteur_libre.resources.download import DownloadError
from tableauteur_libre.text import plain

MIRROR = "https://gutenberg.pglaf.org/cache/epub/{n}/pg{n}.txt"
BOOK_PAGE = "https://www.gutenberg.org/ebooks/{n}"
SHIFT = 20  # sentences per book: at most 2**20
FAILURES_MAX = 5  # books in a row that cannot be fetched before the job stops
YEARS = 71  # dead in or before the current year minus 71
# The authors "morts pour la France" have 30 more years (art. L123-10 of the Code de la propriété intellectuelle).
# No court has said whether they add to the 70, so they do here: dead in or before the current year minus 101. The
# ordinary wartime extensions need nothing: the Cour de cassation held in 2007 (Monet, Boldini) that the 70 years
# include them. Those who died before 1926 are past the 100 years; the list holds the others, as (surname, year of
# death): Wikisource's "Aide:Auteurs morts pour la France" (revision of 2026-09-26), and as a precaution Jean
# Prévost and Jean Cavaillès, killed in 1944, whose status was not confirmed. A namesake who died the same year is
# left out too: that costs a book, never a protected text.
EXTRA_YEARS = 30
MORTS_POUR_LA_FRANCE = frozenset({
    ("arthuys", 1943), ("basch", 1944), ("bloch", 1944), ("brossolette", 1944), ("cavailles", 1944),
    ("cremieux", 1944), ("decour", 1942), ("desbordes", 1944), ("desnos", 1945), ("dietrich", 1944),
    ("fondane", 1944), ("halbwachs", 1945), ("jacob", 1944), ("messac", 1945), ("nemirovsky", 1942),
    ("nizan", 1940), ("politzer", 1942), ("prevost", 1944), ("saintexupery", 1944), ("solomon", 1942),
    ("valois", 1945), ("vernet", 1945), ("zay", 1944),
})

# Roles that add nothing to a plain text: they neither count for the public domain nor leave the book out.
NO_TEXT_ROLES = ("illustrator", "engraver", "composer", "artist", "photographer", "arranger", "publisher",
                 "cartographer", "designer", "lithographer", "printer", "painter", "woodcutter", "etcher")
EXCLUDED = re.compile(r"erotic|dictionar|glossar|vocabular|\bbibles?\b|sacred|translations into")
NOVEL_SHELF = re.compile(r"novels|short stories|fr nouvelles")
NOVEL_SUBJECT = re.compile(r"\bfiction\b|short stories|\bnovels?\b")

_PERSON = re.compile(r"^(?P<name>.*?)(?:,\s*(?P<dates>[^,\[]*\d[^,\[]*?))?\s*(?:\[(?P<role>[^\]]+)\])?\s*$")
_DEATH = re.compile(r"-\s*(?:approximately\s+|ca\.\s*)?(\d{1,4})\??\s*(BCE|BC)?\s*$", re.I)

SCHEMA_BOOKS = """
CREATE TABLE books (id INTEGER PRIMARY KEY, title TEXT NOT NULL, authors TEXT NOT NULL, dates TEXT NOT NULL,
                    issued TEXT NOT NULL, romans INTEGER NOT NULL, sentences INTEGER NOT NULL DEFAULT 0);
CREATE TABLE freq (key TEXT PRIMARY KEY, n INTEGER NOT NULL) WITHOUT ROWID;
"""


# The catalog.

def parse_person(text):
    """"Hugo, Victor, 1802-1885" -> {name, death: 1885, role: "author", years: "1802-1885"}; death None if
    unknown or alive, negative before our era."""
    m = _PERSON.match(text.strip())
    name, dates, role = m.group("name").strip(), (m.group("dates") or "").strip(), (m.group("role") or "Author")
    death = None
    d = _DEATH.search(dates)
    if d:
        death = int(d.group(1)) * (-1 if d.group(2) else 1)
    return {"name": name, "years": dates, "role": role.strip().lower(), "death": death}


def display_name(name):
    """"Hugo, Victor" -> "Victor Hugo"; "Stendhal" and "La Fontaine, Jean de" -> "Jean de La Fontaine"."""
    parts = [p.strip() for p in name.split(",")]
    if len(parts) == 2 and parts[1] and not parts[1].startswith("("):
        return f"{parts[1]} {parts[0]}"
    return name


def surname_key(name):
    """"Saint-Exupéry, Antoine de" -> "saintexupery": the surname, its letters only, without accents."""
    letters = unicodedata.normalize("NFD", name.split(",")[0])
    return "".join(c for c in letters if c.isalpha() and c.isascii()).lower()


def died_for_france(person):
    return (surname_key(person["name"]), person["death"]) in MORTS_POUR_LA_FRANCE


def select(row, year):
    """The book of a catalog row as {id, title, authors, dates, issued, romans}, or None if it is left out.
    `year`: the last year of death allowed (`EXTRA_YEARS` before it for the authors "morts pour la France")."""
    if row.get("Type") != "Text" or row.get("Language", "").strip() != "fr":
        return None
    topics = f"{row.get('Subjects', '')} ; {row.get('Bookshelves', '')}".lower()
    if EXCLUDED.search(topics):
        return None
    people = [parse_person(p) for p in row.get("Authors", "").split(";") if p.strip()]
    if not people:
        return None
    counted = []
    for person in people:
        if person["role"] == "translator":
            return None
        if any(r in person["role"] for r in NO_TEXT_ROLES):
            continue
        if person["death"] is None or person["death"] > year:
            return None
        if died_for_france(person) and person["death"] > year - EXTRA_YEARS:
            return None
        counted.append(person)
    if not counted:
        return None
    authors = [p for p in counted if p["role"] == "author"] or counted
    try:
        book = int(row["Text#"])
    except (KeyError, ValueError):
        return None
    shelves = row.get("Bookshelves", "").lower()
    romans = bool(NOVEL_SHELF.search(shelves) or NOVEL_SUBJECT.search(row.get("Subjects", "").lower()))
    return {
        "id": book,
        "title": " ".join(row.get("Title", "").split()),
        "authors": ", ".join(display_name(p["name"]) for p in authors),
        "dates": ", ".join(p["years"] for p in authors if p["years"]),
        "issued": row.get("Issued", ""),
        "romans": romans,
    }


def read_catalog(path, year, kind="romans", limit=0):
    """The books chosen, in the catalog's order: all of them for "tous", the novels for "romans"."""
    books = []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "Text#" not in reader.fieldnames or "Authors" not in reader.fieldnames:
            raise BuildError("Ce fichier n'est pas le catalogue du Project Gutenberg.")
        for row in reader:
            book = select(row, year)
            if book and (kind == "tous" or book["romans"]):
                books.append(book)
    books.sort(key=lambda b: b["id"])
    return books[:limit] if limit else books


# The texts.

_START = re.compile(r"^\*{3}\s*START OF (?:THE|THIS) PROJECT GUTENBERG E-?BOOK.*$", re.I | re.M)
_END = re.compile(r"^\*{3}\s*END OF (?:THE|THIS) PROJECT GUTENBERG E-?BOOK", re.I | re.M)
_CREDIT = re.compile(r"^(?:produced by|e-?text prepared by|this (?:e-?book|e-?text|file) was produced|"
                     r"transcriber'?s? note|note du transcripteur|updated editions|an anonymous volunteer)", re.I)
_ITALICS = re.compile(r"(?<!\w)_(?=\S)(.+?)(?<=\S)_(?!\w)", re.S)
_NOTE_MARK = re.compile(r"\[\d{1,3}\]|\{\d{1,3}\}")
_BRACKETED = re.compile(r"^\[(?:illustration|note|footnote|sidenote)", re.I)
_CONTENTS = re.compile(r"\.{4,}|\s\d{1,4}\s*$|^(?:chapitre|livre|partie|table|sommaire)\b", re.I)
_SENTENCE_END = re.compile(r"[.!?…]+(?:\s*[»”\")])*(?=\s+[«“\"—–-]?\s*[A-ZÀ-ÖØ-ÞŒ])")
_ABBREVIATION = re.compile(r"(?:\b(?:M|MM|Mme|Mmes|Mlle|Mlles|Mgr|Mr|Mrs|Messrs|Dr|St|Ste|Sts|cf|etc|p|t|vol|ch|chap|art|fig|"
                           r"No|no|n°|av|J\.-C)|\b[A-ZÀ-ÖØ-Þ])\.$")
_HEADING = re.compile(r"^(?:[A-ZÀ-ÖØ-ÞŒ]{2,}\b[\s.,:;—-]*(?:[IVXLC]+\b|\d+)?[\s.,:;—-]*)+(?=[A-ZÀ-ÖØ-ÞŒ][a-zà-ÿœ])")
_TOC_ENTRY = re.compile(r"\b(?:CHAPITRE|Chapitre|CHAP\.|LIVRE|Livre)\s+(?:[IVXLC]+|\d+|PREMIER|premier)\b")
_DASH = re.compile(r"\s*--+\s*")  # the plain texts write a dash of dialogue "--"
WORD = re.compile(r"[^\W\d_]+")
SENTENCE_MIN, SENTENCE_MAX = 30, 600


def strip_gutenberg(text):
    """The book's own text: from after Project Gutenberg's header to before its licence, without the credits of
    those who prepared the file. None without the header (not a Project Gutenberg file)."""
    start = _START.search(text)
    if not start:
        return None
    end = _END.search(text, start.end())
    body = text[start.end():end.start() if end else len(text)]
    paragraphs = re.split(r"\n\s*\n", body.strip())
    while paragraphs and _CREDIT.match(paragraphs[0].strip()):
        paragraphs.pop(0)
    return "\n\n".join(paragraphs)


def paragraphs(text):
    """The paragraphs of prose: lines joined, italics marks and note calls removed, a heading in capitals at the
    start dropped ("CHAPITRE VII Comment une vieille…"); headings (few lower-case letters), tables of contents and
    bracketed notes left out."""
    for block in re.split(r"\n\s*\n", text):
        para = " ".join(block.split())
        if len(para) < SENTENCE_MIN or _BRACKETED.match(para):
            continue
        if sum(c.islower() for c in para) < len(para) / 3:  # a heading in capitals, a table of numbers
            continue
        if len(_TOC_ENTRY.findall(para)) >= 3:  # a table of contents written as one paragraph
            continue
        para = _ITALICS.sub(r"\1", para)
        para = _NOTE_MARK.sub("", para)
        para = _DASH.sub(" — ", para).strip()
        para = " ".join(_HEADING.sub("", para).split())
        if len(para) < 120 and _CONTENTS.search(para):
            continue
        yield para


def sentences(paragraph):
    """The paragraph cut after a full stop, a question or exclamation mark or an ellipsis followed by a capital,
    except after an abbreviation or an initial ("M. Dupont", "J. Hetzel")."""
    out, start = [], 0
    for m in _SENTENCE_END.finditer(paragraph):
        piece = paragraph[start:m.end()]
        if _ABBREVIATION.search(piece.rstrip(" »”\")")):
            continue
        out.append(piece.strip())
        start = m.end()
    out.append(paragraph[start:].strip())
    for s in out:
        if SENTENCE_MIN <= len(s) <= SENTENCE_MAX and sum(c.islower() for c in s) > len(s) / 2:
            yield s


def readable(text):
    """False for a text whose accents were lost or garbled by a wrong encoding: French has an "é" every few
    hundred letters."""
    return text.count("é") * 2000 >= len(text)


def read_text(path):
    data = path.read_bytes()
    if data[:2] == b"\x1f\x8b":
        try:
            data = gzip.decompress(data)
        except (OSError, EOFError) as err:
            raise ValueError(f"compressed file damaged: {err}") from err
    return data.decode("utf-8-sig", errors="replace")


# The database.

def fts_kind():
    """"fts5", else "fts4", the full-text index this SQLite offers; BuildError if neither."""
    probe = sqlite3.connect(":memory:")
    try:
        for kind, sql in (("fts5", "CREATE VIRTUAL TABLE t USING fts5(x, tokenize='unicode61 remove_diacritics 0')"),
                          ("fts4", "CREATE VIRTUAL TABLE t USING fts4(x, tokenize=unicode61 'remove_diacritics=0')")):
            try:
                probe.execute(sql)
                return kind
            except sqlite3.OperationalError:
                continue
    finally:
        probe.close()
    raise BuildError("Cette version de SQLite n'a pas d'index plein texte (FTS5 ou FTS4).")


def create_index(db, kind):
    if kind == "fts5":
        db.execute("CREATE VIRTUAL TABLE sentences USING fts5(text, tokenize='unicode61 remove_diacritics 0')")
    else:
        db.execute("CREATE VIRTUAL TABLE sentences USING fts4(text, tokenize=unicode61 'remove_diacritics=0')")


def lexique_keys(ctx):
    """Every form of Lexique, as a key: only those words are counted."""
    db = ctx.dependency("lexique")
    try:
        return {key for (key,) in db.execute("SELECT key FROM spellings")}
    finally:
        db.close()


def build(ctx):
    year = date.today().year - YEARS
    kind = ctx.options.get("set", "romans")
    limit = int(ctx.options.get("max_books", 0) or 0)
    fts = fts_kind()
    ctx.db.executescript(SCHEMA_BOOKS)
    create_index(ctx.db, fts)
    keys = lexique_keys(ctx)

    catalog = ctx.fetch(ctx.resource.files[0], span=(0.0, 0.03), step="Téléchargement du catalogue")
    ctx.progress(0.03, "Choix des livres")
    try:
        books = read_catalog(catalog, year, kind, limit)
    except (UnicodeDecodeError, csv.Error) as err:
        raise BuildError(f"Catalogue illisible : {err}") from err
    if not books:
        raise BuildError("Aucun livre ne répond aux critères dans le catalogue.")

    counts, tokens, kept, skipped, failures = {}, 0, 0, 0, 0
    for i, book in enumerate(books):
        ctx.check()
        fraction = 0.04 + 0.92 * i / len(books)
        ctx.progress(fraction, "Téléchargement et lecture des livres", "downloading",
                     {"done": i, "total": len(books), "unit": "livres"})
        file = File(MIRROR.format(n=book["id"]), 0)
        try:
            path = ctx.fetch(file, step="Téléchargement et lecture des livres", quiet=True, gzip=True)
        except DownloadError:
            skipped += 1
            failures += 1
            if failures >= FAILURES_MAX:
                raise BuildError("Le miroir du Project Gutenberg ne répond plus. Réessayez plus tard : les livres "
                                 "déjà téléchargés seront gardés.") from None
            continue
        failures = 0
        try:
            text = strip_gutenberg(read_text(path))
        except (OSError, ValueError):
            text = None
        if text is not None and not readable(text):
            text = None
        if text is None:
            skipped += 1
            continue
        rows = []
        for para in paragraphs(text):
            for s in sentences(para):
                if len(rows) >= 1 << SHIFT:
                    break
                rows.append(((book["id"] << SHIFT) | len(rows), s))
                for w in WORD.findall(s):
                    key = plain(w.lower())
                    tokens += 1
                    if key in keys:
                        counts[key] = counts.get(key, 0) + 1
        ctx.insert("INSERT INTO sentences (rowid, text) VALUES (?, ?)", rows)
        ctx.db.execute("INSERT INTO books VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (book["id"], book["title"], book["authors"], book["dates"], book["issued"],
                        int(book["romans"]), len(rows)))
        kept += bool(rows)
    if not kept:
        raise BuildError("Aucun livre n'a pu être lu.")

    ctx.progress(0.97, "Fréquences des mots")
    ctx.insert("INSERT INTO freq VALUES (?, ?)", counts.items())
    if fts == "fts5":
        ctx.progress(0.98, "Optimisation de l'index")
        ctx.db.execute("INSERT INTO sentences (sentences) VALUES ('optimize')")
    return {"books": kept, "skipped": skipped, "tokens": tokens, "fts": fts, "set": kind, "year": year}
