"""Builds WOLF, as the Open Multilingual Wordnet packages it (wn-data-fra.tab: "synset<TAB>fra:lemma<TAB>word"),
into wolf.sqlite3.

Table:
- lemmas: each word of each synset (a set of words sharing one meaning), with its key (text.plain, lower case) and
  the synset's part of speech (n, v, a, r, s: the letter after its number).
"""
from tableauteur_libre.resources.build import BuildError
from tableauteur_libre.text import plain

SCHEMA = """
CREATE TABLE lemmas (synset TEXT NOT NULL, word TEXT NOT NULL, key TEXT NOT NULL, pos TEXT NOT NULL);
"""


def rows(path):
    with open(path, encoding="utf-8") as f:
        first = f.readline()
        if "WOLF" not in first:
            raise BuildError("Ce fichier n'est pas celui de WOLF.")
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 3 or parts[1] != "fra:lemma" or not parts[2].strip():
                continue
            synset, word = parts[0], parts[2].strip()
            yield synset, word, plain(word).lower(), synset.rsplit("-", 1)[-1]


def build(ctx):
    ctx.db.executescript(SCHEMA)
    path = ctx.fetch(ctx.resource.files[0], span=(0.0, 0.5), step="Téléchargement de WOLF")
    ctx.progress(0.55, "Lecture des synsets")
    try:
        count = ctx.insert("INSERT INTO lemmas VALUES (?, ?, ?, ?)", rows(path))
    except UnicodeDecodeError as err:
        raise BuildError(f"Fichier de WOLF illisible : {err}") from err
    if not count:
        raise BuildError("Aucun mot dans le fichier de WOLF.")
    ctx.progress(0.9, "Index")
    ctx.db.executescript("CREATE INDEX lemmas_key ON lemmas (key); CREATE INDEX lemmas_synset ON lemmas (synset);")
    return {"lemmas": count}
