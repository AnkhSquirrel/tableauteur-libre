"""Builds Tatoeba's French sentences into tatoeba.sqlite3, for Exemples.

Three files from Tatoeba's weekly exports, read as streams: the members' languages (user_languages.tar.bz2: language,
level from 0 to 5, member, details), the origin of each French sentence (fra_sentences_base.tsv.bz2: id, then 0 for
one written as it is, the id of the sentence it translates, or \\N if unknown) and the French sentences
(fra_sentences_detailed.tsv.bz2: id, language, text, member, added, modified). Only the sentences of a member who
gives French as their native language (level 5) are kept, as a check of their French, and of those only the ones
first written in French: a translation, or a sentence whose origin is unknown, is left out. None without a member,
since CC BY asks to name the author of each.

Tables:
- sentences: an FTS5 table (FTS4 if this SQLite lacks FTS5) with `remove_diacritics 0`; its rowid is Tatoeba's id.
- info: id, the member who wrote it, its length in characters.
"""
import bz2
import io
import tarfile

from tableauteur_libre.resources.build import BuildError, create_index, fts_kind, last_modified, optimize_index

LANGUAGES = "user_languages.csv"  # in user_languages.tar.bz2
NATIVE = "5"
ORIGINAL = "0"  # the base of a sentence written as it is, not translated from another
SCHEMA = "CREATE TABLE info (id INTEGER PRIMARY KEY, user TEXT NOT NULL, length INTEGER NOT NULL);"


def native_speakers(path):
    """The members who give French as their native language."""
    with tarfile.open(path, "r:bz2") as archive:
        try:
            member = archive.extractfile(LANGUAGES)
        except KeyError:
            member = None
        if member is None:
            raise BuildError("Fichier des langues de Tatoeba inattendu : relancez l'installation.")
        users = set()
        for line in io.TextIOWrapper(member, encoding="utf-8", errors="replace"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 3 and parts[0] == "fra" and parts[1] == NATIVE and parts[2]:
                users.add(parts[2])
    return users


def originals(path):
    """The ids of the French sentences first written in French."""
    ids = set()
    with bz2.open(path, "rt", encoding="utf-8", errors="replace") as lines:
        for line in lines:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[1] == ORIGINAL and parts[0].isdigit():
                ids.add(int(parts[0]))
    return ids


def rows_of(path, users):
    """(id, text, user) of each sentence kept."""
    with bz2.open(path, "rt", encoding="utf-8", errors="replace") as lines:
        for line in lines:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 4 or parts[1] != "fra" or parts[3] not in users:
                continue
            text = parts[2].strip()
            try:
                sid = int(parts[0])
            except ValueError:
                continue
            if text:
                yield sid, text, parts[3]


def build(ctx):
    db = ctx.db
    db.executescript(SCHEMA)
    fts = fts_kind()
    create_index(db, fts, "sentences")
    sentences_file, languages_file, base_file = ctx.resource.files
    languages = ctx.fetch(languages_file, span=(0.0, 0.03), step="Téléchargement des langues des membres")
    try:
        users = native_speakers(languages)
    except (OSError, EOFError, tarfile.TarError) as err:
        raise BuildError(f"Fichier des langues de Tatoeba illisible ({err}) : relancez l'installation.") from err
    if not users:
        raise BuildError("Aucun membre de Tatoeba de langue maternelle française dans le fichier des langues.")
    base = ctx.fetch(base_file, span=(0.03, 0.12), step="Téléchargement de l'origine des phrases")
    try:
        first_in_french = originals(base)
    except (OSError, EOFError) as err:  # a damaged file: checked by size only, it may be
        raise BuildError(f"Fichier de l'origine des phrases de Tatoeba illisible ({err}) : relancez "
                         "l'installation.") from err
    if not first_in_french:
        raise BuildError("Aucune phrase écrite d'abord en français dans le fichier de l'origine des phrases.")
    path = ctx.fetch(sentences_file, span=(0.12, 0.5), step="Téléchargement des phrases")
    ctx.progress(0.5, "Lecture des phrases")
    kept, translated, batch = 0, 0, []

    def flush():
        ctx.insert("INSERT INTO sentences (rowid, text) VALUES (?, ?)", [(sid, text) for sid, text, _ in batch])
        ctx.insert("INSERT INTO info VALUES (?, ?, ?)", [(sid, user, len(text)) for sid, text, user in batch])
        batch.clear()

    try:
        for row in rows_of(path, users):
            if row[0] not in first_in_french:
                translated += 1
                continue
            batch.append(row)
            kept += 1
            if len(batch) >= 20_000:
                flush()
                ctx.progress(0.5, "Lecture des phrases", detail={"done": kept, "unit": "phrases"})
    except (OSError, EOFError) as err:  # a damaged file: checked by size only, it may be
        raise BuildError(f"Fichier des phrases de Tatoeba illisible ({err}) : relancez l'installation.") from err
    flush()
    if not kept:
        raise BuildError("Aucune phrase en français dans le fichier de Tatoeba.")
    ctx.progress(0.95, "Optimisation de l'index")
    optimize_index(db, fts, "sentences")
    ctx.done_with(path)
    ctx.done_with(base)
    ctx.done_with(languages)
    return {"sentences": kept, "translated": translated, "members": len(users), "fts": fts,
            "version": last_modified(ctx.files.get(sentences_file.name, {}))}
