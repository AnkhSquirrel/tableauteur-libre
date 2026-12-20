"""Sentences that use a word, from the Wiktionnaire's quotations (GET /api/quotes?w=&f=form|form…&offset=) or from
Tatoeba (GET /api/tatoeba?…, the same). The forms are those of Exemples (lookup/examples.py): the word, or the forms
of the tense shown in Conjugaison, each an exact phrase of the full-text index, marked in each sentence.

The quotations from the last 70 years come first, those that books in the public domain cannot give; then the
older ones, then those whose reference gives no year. Tatoeba's sentences come by length, those near IDEAL first:
most are short, and a longer one shows more of the word's use. In each group, an order that changes with the word
but not from one search to the next.
"""
import sqlite3
import urllib.parse
import zlib
from datetime import date

from tableauteur_libre.lookup import BadRequest, NotFound
from tableauteur_libre.lookup.examples import SCAN_MAX, asked, marker, marks, match_query, phrases
from tableauteur_libre.resources.build_gutenberg import YEARS

PAGE = 20
IDEAL = 80  # Tatoeba: the sentence length preferred, in characters
SENTENCE_PAGE = "https://tatoeba.org/fr/sentences/show/{id}"


def entry_url(word):
    return "https://fr.wiktionary.org/wiki/" + urllib.parse.quote(word.replace(" ", "_")) + "#Fran%C3%A7ais"


def matches(db, index, info, columns, seqs):
    """(rowid, *columns of `info`) of the rows of the full-text table `index` that hold one of the phrases, at most
    SCAN_MAX. `info`: the table beside the index, whose `id` is its rowid."""
    picked = "".join(f", i.{c}" for c in columns)
    sql = (f"SELECT {index}.rowid{picked} FROM {index} JOIN {info} AS i ON i.id = {index}.rowid "
           f"WHERE {index} MATCH ? LIMIT ?")
    return db.execute(sql, (match_query(seqs), SCAN_MAX)).fetchall()


def texts_of(db, table, rowids):
    out = {}
    for i in range(0, len(rowids), 500):
        part = rowids[i:i + 500]
        out.update(db.execute(f"SELECT rowid, text FROM {table} WHERE rowid IN ({','.join('?' * len(part))})", part))
    return out


def answer(word, forms, offset, total, items):
    return {"word": word, "forms": forms, "total": total, "capped": total >= SCAN_MAX, "offset": offset,
            "next": offset + PAGE, "more": offset + PAGE < total, "excerpts": items}


def quotes(store, word, forms, offset=0):
    seqs = phrases(forms)
    if not seqs:
        raise BadRequest("Question invalide")
    with store.open("wiktionnaire") as db:
        try:
            rows = matches(db, "quotes", "quote_refs", ("year",), seqs)
        except sqlite3.OperationalError:  # built by an older version, without the quotations: Ressources offers
            raise NotFound(word) from None  # its update, and the panel asks its next source
        if not rows:
            raise NotFound(word)
        seed, recent = word.encode("utf-8"), date.today().year - YEARS
        rows.sort(key=lambda r: (2 if r[1] is None else 0 if r[1] > recent else 1,
                                 zlib.crc32(seed + str(r[0]).encode())))
        page = [r[0] for r in rows[offset:offset + PAGE]]
        texts = texts_of(db, "quotes", page)
        refs = {}
        if page:
            marks_ = ",".join("?" * len(page))
            sql = f"SELECT id, word, ref FROM quote_refs WHERE id IN ({marks_})"
            refs = {r[0]: r[1:] for r in db.execute(sql, page)}
    pattern = marker(seqs)
    items = []
    for r in page:
        if r in texts and r in refs:
            entry, ref = refs[r]
            items.append({"text": texts[r], "marks": marks(pattern, texts[r]), "ref": ref, "entry": entry,
                          "url": entry_url(entry)})
    return answer(word, forms, offset, len(rows), items)


def quotes_query(store, query):
    return quotes(store, *asked(query))


def tatoeba(store, word, forms, offset=0):
    seqs = phrases(forms)
    if not seqs:
        raise BadRequest("Question invalide")
    with store.open("tatoeba") as db:
        rows = matches(db, "sentences", "info", ("length",), seqs)
        if not rows:
            raise NotFound(word)
        seed = word.encode("utf-8")
        rows.sort(key=lambda r: (abs(r[1] - IDEAL) // 20, zlib.crc32(seed + str(r[0]).encode())))
        page = [r[0] for r in rows[offset:offset + PAGE]]
        texts = texts_of(db, "sentences", page)
        users = {}
        if page:
            marks_ = ",".join("?" * len(page))
            users = dict(db.execute(f"SELECT id, user FROM info WHERE id IN ({marks_})", page))
    pattern = marker(seqs)
    items = [{"text": texts[r], "marks": marks(pattern, texts[r]), "user": users[r], "url": SENTENCE_PAGE.format(id=r)}
             for r in page if r in texts and r in users]
    return answer(word, forms, offset, len(rows), items)


def tatoeba_query(store, query):
    return tatoeba(store, *asked(query))
