"""Builds Google Books Ngram's French 1-grams (version 20200217) into ngram.sqlite3: how often each word of Lexique
appears in the books of each year, 1800 to 2019, and how many words the books of each year hold.

The six files (5.3 GB compressed, about 18 GB of text) are read one at a time, as a stream, and deleted once read:
lines "ngram<TAB>year,matches,volumes<TAB>…". An n-gram tagged with a part of speech ("maison_NOUN") is left out,
so is one that is not a form of Lexique; capitals are merged ("Maison" and "maison" are one). What a file gives is
saved beside the downloads (<file>.counts.gz) before the file is deleted, so a job resumed after an interruption
does not download it again.

Tables:
- counts: key (text.plain, lower case) -> zlib of YEARS unsigned 32-bit counts, little-endian, from START.
- totals: year -> words in that year's books (totalcounts-1).
"""
import gzip
import json
import sys
import zlib
from array import array

from tableauteur_libre.resources.build import BuildError
from tableauteur_libre.text import plain

START, END = 1800, 2019
YEARS = END - START + 1
CAP = 2 ** 32 - 1

SCHEMA = """
CREATE TABLE counts (key TEXT PRIMARY KEY, data BLOB NOT NULL) WITHOUT ROWID;
CREATE TABLE totals (year INTEGER PRIMARY KEY, words INTEGER NOT NULL);
"""


def pack(values):
    a = array("I", values)
    if sys.byteorder != "little":
        a.byteswap()
    return zlib.compress(a.tobytes(), 6)


def unpack(blob):
    a = array("I")
    a.frombytes(zlib.decompress(blob))
    if sys.byteorder != "little":
        a.byteswap()
    return a


def read_totals(path):
    """{year: words} from totalcounts-1: tab-separated "year,matches,pages,volumes"."""
    out = {}
    for field in path.read_text(encoding="ascii").split():
        parts = field.split(",")
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            year = int(parts[0])
            if START <= year <= END:
                out[year] = int(parts[1])
    if not out:
        raise BuildError("Fichier des totaux illisible.")
    return out


def read_file(path, keys, ctx, span):
    """{key: list of YEARS counts} for the forms of Lexique in one 1-gram file."""
    found = {}
    start, end = span
    size = path.stat().st_size or 1
    with open(path, "rb") as raw, gzip.open(raw, "rt", encoding="utf-8", errors="replace") as lines:
        for n, line in enumerate(lines):
            if n % 200_000 == 0:
                ctx.check()
                ctx.progress(start + (end - start) * raw.tell() / size, "Lecture des fréquences")
            tab = line.find("\t")
            if tab <= 0:
                continue
            ngram = line[:tab]
            if "_" in ngram:
                continue
            key = plain(ngram.lower())
            if key not in keys:
                continue
            values = found.get(key)
            if values is None:
                values = found[key] = [0] * YEARS
            for field in line[tab + 1:].split("\t"):
                comma = field.find(",")
                year = int(field[:comma]) if comma > 0 else 0
                if START <= year <= END:
                    second = field.find(",", comma + 1)
                    values[year - START] += int(field[comma + 1:second if second > 0 else None])
    return found


def save_counts(path, found):
    """What one file gave, beside the downloads: a resumed job reads it instead of downloading the file again."""
    temp = path.with_name(path.name + ".tmp")
    with gzip.open(temp, "wt", encoding="utf-8") as f:
        for key, values in found.items():
            f.write(json.dumps([key, values], ensure_ascii=False) + "\n")
    temp.replace(path)


def load_counts(path):
    found = {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            key, values = json.loads(line)
            found[key] = values
    return found


def merge(db, found):
    """Adds one file's counts to the table: the capitals of a word may be in another file."""
    keys = list(found)
    for i in range(0, len(keys), 500):
        part = keys[i:i + 500]
        marks = ",".join("?" * len(part))
        old = dict(db.execute(f"SELECT key, data FROM counts WHERE key IN ({marks})", part))
        rows = []
        for key in part:
            values = found[key]
            if key in old:
                values = [a + b for a, b in zip(unpack(old[key]), values)]
            rows.append((key, pack(min(v, CAP) for v in values)))
        db.executemany("INSERT OR REPLACE INTO counts VALUES (?, ?)", rows)


def lexique_keys(ctx):
    db = ctx.dependency("lexique")
    try:
        return {key for (key,) in db.execute("SELECT key FROM spellings") if " " not in key}
    finally:
        db.close()


def build(ctx):
    ctx.db.executescript(SCHEMA)
    keys = lexique_keys(ctx)
    totals_file, *files = ctx.resource.files
    totals = read_totals(ctx.fetch(totals_file, step="Téléchargement des totaux"))
    ctx.insert("INSERT INTO totals VALUES (?, ?)", sorted(totals.items()))
    whole = sum(f.size for f in files) or 1
    done = 0
    for file in files:
        share = file.size / whole
        start = 0.01 + 0.97 * done / whole
        saved = ctx.downloads / (file.name + ".counts.gz")
        if saved.exists():
            found = load_counts(saved)
        else:
            path = ctx.fetch(file, span=(start, start + 0.97 * share * 0.4), step=f"Téléchargement de {file.name}")
            try:
                found = read_file(path, keys, ctx, (start + 0.97 * share * 0.4, start + 0.97 * share))
            except (OSError, EOFError, ValueError, zlib.error) as err:
                path.unlink()  # damaged: downloaded again on the next attempt
                raise BuildError(f"Fichier illisible ({file.name}) : {err}") from err
            save_counts(saved, found)
            ctx.done_with(path)
        merge(ctx.db, found)
        done += file.size
    count = ctx.db.execute("SELECT count(*) FROM counts").fetchone()[0]
    if not count:
        raise BuildError("Aucun mot de Lexique dans les fichiers.")
    return {"words": count, "years": f"{START}-{END}"}
