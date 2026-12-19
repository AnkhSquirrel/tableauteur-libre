"""Autour du mot (GET /api/around?w=&source=gutenberg|wiktionnaire&lemma=): the words found near a word, and its
etymology.

- gutenberg: the "Mots associés". Up to SAMPLE sentences of the books that hold a form of the word (its forms
  from Lexique, the sentences spread over all those that match), the words within WINDOW words of each
  occurrence, grouped by lemma (Lexique, the reading most frequent in books), content words only (nouns,
  adjectives, verbs but the auxiliaries, adverbs in "-ment"). Each is scored by Dunning's log-likelihood (G²):
  how much more often it comes near the word than its frequency in all the books (the table `freq`) predicts.
- wiktionnaire: the words the Wiktionnaire derives from the word (dérivés) and those it relates to it
  (apparentés).

Both add the Wiktionnaire's etymology when it is installed.
"""
import math
import re

from tableauteur_libre.config import WORD_MAX
from tableauteur_libre.lookup import BadRequest, Missing, NotFound
from tableauteur_libre.lookup.definition import page_url, rows_for
from tableauteur_libre.resources.build_gutenberg import SHIFT
from tableauteur_libre.text import clean, plain, split_pronoun

SAMPLE = 2000  # sentences read
SCAN_MAX = 100_000  # matching sentences among which they are chosen
WINDOW = 5  # words on each side
TOP = 30
COUNT_MIN = 3  # a word seen fewer times near the word is not scored
CONTENT = ("NOM", "ADJ", "VER")
LIGHT = {"être", "avoir"}  # auxiliaries, near every verb
_TOKEN = re.compile(r"[^\W\d_]+")
_LETTER = re.compile(r"[^\W\d_]")


def chunks(items, size=500):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def g2(a, b, c, d):
    """Dunning's log-likelihood for the table [[a, b], [c, d]]: a the word near, b the other words near, c the word
    elsewhere, d the other words elsewhere."""
    n = a + b + c + d
    total = 0.0
    for o, row, col in ((a, a + b, a + c), (b, a + b, b + d), (c, c + d, a + c), (d, c + d, b + d)):
        if o > 0:
            total += o * math.log(o * n / (row * col))
    return 2 * total


# --- Lexique -------------------------------------------------------------------------------------------------------

def forms_of(lex, lemma):
    """The forms of `lemma` in Lexique (keys), or the lemma alone."""
    keys = {k for (k,) in lex.execute("SELECT DISTINCT key FROM forms WHERE lemma = ?", (lemma,))}
    return keys or {plain(lemma.lower())}


def readings(lex, keys):
    """{key: (lemma, pos)}: for each form, its reading most frequent in books."""
    out, best = {}, {}
    for part in chunks(list(keys)):
        marks = ",".join("?" * len(part))
        for key, lemma, pos, books in lex.execute(
                f"SELECT key, lemma, pos, books FROM forms WHERE key IN ({marks})", part):
            if key not in best or books > best[key]:
                best[key] = books
                out[key] = (lemma, pos)
    return out


def content(lemma, pos):
    if lemma in LIGHT:
        return False
    return pos in CONTENT or (pos == "ADV" and lemma.endswith("ment"))


# --- Gutenberg ------------------------------------------------------------------------------------------------------

def sample(db, seqs):
    """Up to SAMPLE sentences holding one of the token sequences, spread over all those that match."""
    query = " OR ".join('"' + " ".join(s) + '"' for s in seqs)
    rowids = [r for (r,) in db.execute("SELECT rowid FROM sentences WHERE sentences MATCH ? LIMIT ?",
                                       (query, SCAN_MAX))]
    if len(rowids) > SAMPLE:
        step = len(rowids) / SAMPLE
        rowids = [rowids[int(i * step)] for i in range(SAMPLE)]
    texts = []
    for part in chunks(rowids):
        marks = ",".join("?" * len(part))
        texts.extend(t for (t,) in db.execute(f"SELECT text FROM sentences WHERE rowid IN ({marks})", part))
    return texts, len({r >> SHIFT for r in rowids})


def windows(texts, seqs):
    """{key: count} of the words within WINDOW of each occurrence of a sequence, the occurrences, and the words
    counted in all."""
    counts, found, total = {}, 0, 0
    lengths = sorted({len(s) for s in seqs}, reverse=True)
    wanted = set(seqs)
    for text in texts:
        tokens = [plain(t.lower()) for t in _TOKEN.findall(text)]
        i = 0
        while i < len(tokens):
            n = next((n for n in lengths if tuple(tokens[i:i + n]) in wanted), 0)
            if not n:
                i += 1
                continue
            found += 1
            for j in list(range(max(0, i - WINDOW), i)) + list(range(i + n, min(len(tokens), i + n + WINDOW))):
                counts[tokens[j]] = counts.get(tokens[j], 0) + 1
                total += 1
            i += n
    return counts, found, total


def associated(store, word, lemma):
    with store.open("lexique") as lex:
        keys = forms_of(lex, lemma)
        seqs = [tuple(plain(t.lower()) for t in _TOKEN.findall(k)) for k in keys]
        seqs = [s for s in seqs if s]
        with store.open("gutenberg") as db:
            texts, books = sample(db, seqs)
            if not texts:
                return None
            counts, found, near = windows(texts, seqs)
            read = readings(lex, counts)
            by_lemma = {}
            for key, n in counts.items():
                if len(key) < 2:  # "l'", "s'", "qu'": elided words
                    continue
                lemma_pos = read.get(key)
                if not lemma_pos or not content(*lemma_pos) or key in keys or lemma_pos[0] == lemma:
                    continue
                by_lemma.setdefault(lemma_pos[0], [0, set()])
                by_lemma[lemma_pos[0]][0] += n
                by_lemma[lemma_pos[0]][1].add(key)
            by_lemma = {k: v for k, v in by_lemma.items() if v[0] >= COUNT_MIN}
            corpus = {}
            all_forms = {}
            for part in chunks(list(by_lemma)):
                marks = ",".join("?" * len(part))
                for key, lem in lex.execute(f"SELECT DISTINCT key, lemma FROM forms WHERE lemma IN ({marks})", part):
                    all_forms.setdefault(lem, set()).add(key)
            freq_keys = sorted({k for ks in all_forms.values() for k in ks})
            freq = {}
            for part in chunks(freq_keys):
                marks = ",".join("?" * len(part))
                freq.update(db.execute(f"SELECT key, n FROM freq WHERE key IN ({marks})", part))
            for lem, ks in all_forms.items():
                # A form shared by two lemmas counts for each: an approximation the ranking tolerates.
                corpus[lem] = sum(freq.get(k, 0) for k in ks)
            tokens = int(dict(db.execute("SELECT key, value FROM meta")).get("tokens", 0) or 0)
    scored = []
    for lem, (a, _) in by_lemma.items():
        c = max(corpus.get(lem, 0) - a, 0)
        b = near - a
        d = max(tokens - near - c, 1)
        if a * (c + d) <= c * (a + b):  # not more frequent near the word than elsewhere
            continue
        scored.append({"word": lem, "score": round(g2(a, b, c, d), 1), "count": a})
    scored.sort(key=lambda w: -w["score"])
    if not scored:
        return None
    return {"words": scored[:TOP], "sentences": len(texts), "books": books, "occurrences": found}


# --- Wiktionnaire ---------------------------------------------------------------------------------------------------

def has_letters(word):
    return bool(_LETTER.search(word))


def entry_parts(db, word):
    """(etymologies [{title, text}], derived, related) of the word's entries, each once."""
    own, _ = rows_for(db, word)
    etymology, seen, derived, related = [], set(), [], []
    for entry in own:
        for text in entry.get("etymology_texts", ()):
            if text not in seen:
                seen.add(text)
                etymology.append({"title": entry.get("title") or entry.get("pos"), "text": text})
        derived += [w for w in entry.get("derived", ()) if has_letters(w) and w not in derived]
        related += [w for w in entry.get("related", ()) if has_letters(w) and w not in related]
    return etymology, derived, related


def wiktionnaire_parts(store, word, lemma):
    """(the word they are of, etymologies, derived, related): the word's, else its lemma's (a form: "maisons";
    "se lever", whose entry only says that it is the pronominal form of "lever")."""
    if not store.has("wiktionnaire"):
        return None
    with store.open("wiktionnaire") as db:
        parts = entry_parts(db, word)
        if not any(parts) and lemma != word:
            word, parts = lemma, entry_parts(db, lemma)
    return (word, *parts)


def around(store, source, word, lemma):
    if not store.has(source):
        raise Missing(source)
    entry, etymology, derived, related = wiktionnaire_parts(store, word, lemma) or (word, [], [], [])
    answer = {"word": word, "source": source, "etymology": etymology, "entry": entry,
              "url": page_url(entry) if etymology or source == "wiktionnaire" else None}
    if source == "wiktionnaire" and entry != word:
        answer["note"] = f"{word} → {entry}"
    if source == "gutenberg":
        found = associated(store, word, lemma)
        if not found:
            return None
        answer.update(found)
    else:
        if not (derived or related or etymology):
            return None
        answer.update({"derived": derived, "related": related})
    return answer


def around_query(store, query):
    word = clean(query.get("w", [""])[0])
    source = query.get("source", ["gutenberg"])[0]
    lemma = clean(query.get("lemma", [""])[0]) or word
    if not word or len(word) > WORD_MAX or len(lemma) > WORD_MAX or source not in ("gutenberg", "wiktionnaire"):
        raise BadRequest("Question invalide")
    _, bare = split_pronoun(lemma)  # "se lever": the sentences and the derived words of "lever"
    answer = around(store, source, word, bare)
    if answer is None:
        raise NotFound(word)
    return answer
