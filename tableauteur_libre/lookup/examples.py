"""Excerpts of the books that use a word (GET /api/examples?w=&f=form|form…&romans=0|1&offset=): for a verb, the
page sends the forms of the tense shown in Conjugaison ("ai pris", "as pris"…), else the word.

Each form is an exact phrase of the full-text index, any of them (accents count, case does not); "cœur" also
finds "coeur". At most two sentences per book, of a moderate length, the books in an order that changes with the
word but not from one search to the next. The forms are marked in each sentence (code-point offsets).
"""
import re
import zlib

from tableauteur_libre.config import WORD_MAX
from tableauteur_libre.lookup import BadRequest, NotFound
from tableauteur_libre.resources.build_gutenberg import BOOK_PAGE, SHIFT
from tableauteur_libre.text import clean

FORMS_MAX = 16
BOOKS_PAGE = 20  # books per page: up to 40 excerpts
PER_BOOK = 2
SCAN_MAX = 50_000  # matching sentences read at most: past this, the books are taken among those
IDEAL = 160  # the sentence length preferred, in characters
_TOKEN = re.compile(r"\w+")


def variants(form):
    """The form and its spellings with the ligatures written out, which older books use."""
    out = {form}
    for a, b in (("œ", "oe"), ("æ", "ae")):
        out |= {f.replace(a, b) for f in out}
    return out


def phrases(forms):
    """The token sequences to look for, lower case, each once."""
    seen = {}
    for form in forms:
        for v in variants(form.lower()):
            tokens = tuple(_TOKEN.findall(v))
            if tokens:
                seen[tokens] = True
    return list(seen)


def match_query(seqs):
    return " OR ".join('"' + " ".join(t) + '"' for t in seqs)


def marker(seqs):
    """A regex that finds the phrases in a sentence, whatever lies between their words (an apostrophe, spaces)."""
    parts = sorted(("[\\W_]+".join(map(re.escape, t)) for t in seqs), key=len, reverse=True)
    return re.compile(r"(?<!\w)(?:" + "|".join(parts) + r")(?!\w)", re.I)


def marks(pattern, text):
    return [[m.start(), m.end()] for m in pattern.finditer(text)]


def spread(rowids, n):
    """`n` rowids spread over a book's matches, for a choice of lengths."""
    if len(rowids) <= n:
        return rowids
    step = (len(rowids) - 1) / (n - 1)
    return list(dict.fromkeys(rowids[round(i * step)] for i in range(n)))


def examples(store, word, forms, romans=True, offset=0):
    seqs = phrases(forms)
    if not seqs:
        raise BadRequest("Question invalide")
    with store.open("gutenberg") as db:
        kinds = {r for (r,) in db.execute("SELECT DISTINCT romans FROM books")}
        both = kinds == {0, 1}
        rows = [r for (r,) in db.execute("SELECT rowid FROM sentences WHERE sentences MATCH ? LIMIT ?",
                                         (match_query(seqs), SCAN_MAX))]
        if not rows:
            raise NotFound(word)
        by_book = {}
        for rowid in rows:
            by_book.setdefault(rowid >> SHIFT, []).append(rowid)
        if romans and both:
            novels = {b for (b,) in db.execute("SELECT id FROM books WHERE romans = 1")}
            in_scope = {b: r for b, r in by_book.items() if b in novels}
        else:
            in_scope = by_book
        seed = word.encode("utf-8")
        order = sorted(in_scope, key=lambda b: zlib.crc32(seed + str(b).encode()))
        page = order[offset:offset + BOOKS_PAGE]
        candidates = [r for b in page for r in spread(sorted(in_scope[b]), 4)]
        texts = {}
        for i in range(0, len(candidates), 500):
            part = candidates[i:i + 500]
            marks_ = ",".join("?" * len(part))
            texts.update(db.execute(f"SELECT rowid, text FROM sentences WHERE rowid IN ({marks_})", part))
        books = {}
        if page:
            marks_ = ",".join("?" * len(page))
            for row in db.execute(f"SELECT id, title, authors, dates FROM books WHERE id IN ({marks_})", page):
                books[row[0]] = row
    pattern = marker(seqs)
    excerpts = []
    for b in page:
        chosen = sorted((r for r in spread(sorted(in_scope[b]), 4) if r in texts),
                        key=lambda r: abs(len(texts[r]) - IDEAL))[:PER_BOOK]
        _, title, authors, dates = books.get(b, (b, "", "", ""))
        for r in sorted(chosen):
            text = texts[r]
            excerpts.append({"book": b, "title": title, "authors": authors, "dates": dates,
                             "url": BOOK_PAGE.format(n=b), "text": text, "marks": marks(pattern, text)})
    return {
        "word": word, "forms": forms, "romans": bool(romans and both), "both": both,
        "sentences": sum(len(r) for r in in_scope.values()), "books": len(in_scope),
        "capped": len(rows) >= SCAN_MAX, "offset": offset, "next": offset + BOOKS_PAGE,
        "more": offset + BOOKS_PAGE < len(order),
        "excerpts": excerpts,
    }


def asked(query):
    """(word, forms, offset) of a query string, as Exemples sends it to each of its sources; raises BadRequest."""
    word = clean(query.get("w", [""])[0])
    raw = query.get("f", [""])[0]
    forms = [f for f in (clean(x) for x in raw.split("|")) if f][:FORMS_MAX] or [word]
    try:
        offset = max(0, int(query.get("offset", ["0"])[0]))
    except ValueError:
        raise BadRequest("Question invalide") from None
    if not word or len(word) > WORD_MAX or any(len(f) > WORD_MAX for f in forms):
        raise BadRequest("Question invalide")
    return word, forms, offset


def examples_query(store, query):
    word, forms, offset = asked(query)
    return examples(store, word, forms, romans=query.get("romans", ["1"])[0] != "0", offset=offset)
