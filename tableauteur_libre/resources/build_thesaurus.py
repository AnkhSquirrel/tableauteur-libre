"""Builds the French thesaurus of Dicollecte (myThes format: thes_fr.dat, read inside Grammalecte's .oxt package, or
as it is from the fallback) into thesaurus.sqlite3.

myThes: a first line naming the encoding, then for each word "word|n" followed by n lines "(part of speech)|syn|…".
Table:
- entries: one row per such line: the word, its key (text.plain, lower case), the part of speech as written, and
  the synonyms as a JSON list, in the thesaurus's order. "plier(se)" is written "se plier".
"""
import json
import re
import zipfile

from tableauteur_libre.resources.build import BuildError
from tableauteur_libre.text import plain

MEMBER = "dictionaries/thes_fr.dat"
_PRONOMINAL = re.compile(r"^(.*?)\s*\((se|s')\)$")

SCHEMA = """
CREATE TABLE entries (key TEXT NOT NULL, word TEXT NOT NULL, pos TEXT NOT NULL, synonyms TEXT NOT NULL);
"""


def key_of(word):
    return plain(word).lower()


def tidy(word):
    """"plier(se)" -> "se plier", "accroupir(s')" -> "s'accroupir"; spaces trimmed."""
    word = word.strip().replace("’", "'")
    m = _PRONOMINAL.match(word)
    if m:
        return (m.group(2) + (" " if m.group(2) == "se" else "") + m.group(1)).strip()
    return word


def read_lines(path):
    """The thesaurus's lines, from the package or the plain file."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            try:
                info = archive.getinfo(MEMBER)
            except KeyError:
                raise BuildError(f"Fichier absent du paquet : {MEMBER}") from None
            if info.file_size > 100_000_000:
                raise BuildError("Thésaurus inattendu : trop grand.")
            data = archive.read(info)
    else:
        data = path.read_bytes()
    return data.decode("utf-8").split("\n")  # 5 MB: read whole


def rows(lines):
    """(key, word, pos, synonyms JSON) for each meaning line."""
    if not lines or lines[0].strip().upper() not in ("UTF-8", "UTF8"):
        raise BuildError("Ce fichier n'est pas un thésaurus myThes en UTF-8.")
    i = 1
    while i < len(lines):
        head = lines[i].strip()
        i += 1
        if not head or "|" not in head:
            continue
        word, _, count = head.rpartition("|")
        try:
            n = int(count)
        except ValueError:
            continue
        word = tidy(word)
        for line in lines[i:i + n]:
            parts = line.strip().split("|")
            pos = parts[0].strip("() ") if parts and parts[0].startswith("(") else ""
            synonyms = list(dict.fromkeys(w for w in map(tidy, parts[1:]) if w and w != word))
            if word and synonyms:
                yield key_of(word), word, pos, json.dumps(synonyms, ensure_ascii=False)
        i += n


def build(ctx):
    ctx.db.executescript(SCHEMA)
    path = ctx.fetch(ctx.resource.files[0], span=(0.0, 0.5), step="Téléchargement du thésaurus")
    ctx.progress(0.55, "Lecture du thésaurus")
    try:
        lines = read_lines(path)
    except (zipfile.BadZipFile, UnicodeDecodeError, OSError) as err:
        raise BuildError(f"Thésaurus illisible : {err}") from err
    count = ctx.insert("INSERT INTO entries VALUES (?, ?, ?, ?)", rows(lines))
    if not count:
        raise BuildError("Aucun mot dans le thésaurus.")
    ctx.progress(0.9, "Index")
    ctx.db.execute("CREATE INDEX entries_key ON entries (key)")
    return {"lines": count}
