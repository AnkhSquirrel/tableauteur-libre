"""Usage (GET /api/usage?w=word&s=synonym|synonym…): how often each word appears in Google Books' French books of
each year, 1800 to 2019, as a share of all their words, smoothed over SMOOTHING years on each side, as the Ngram
Viewer does by default.
"""
from tableauteur_libre.config import WORD_MAX
from tableauteur_libre.lookup import BadRequest, NotFound
from tableauteur_libre.resources.build_ngram import END, START, unpack
from tableauteur_libre.text import clean, plain, split_pronoun

SMOOTHING = 3
WORDS_MAX = 6  # the word and five synonyms


def smooth(values, k=SMOOTHING):
    """The mean of each value and the k on each side that exist."""
    out = []
    for i in range(len(values)):
        window = values[max(0, i - k):i + k + 1]
        out.append(sum(window) / len(window))
    return out


def series(db, totals, word):
    row = db.execute("SELECT data FROM counts WHERE key = ?", (plain(word.lower()),)).fetchone()
    if not row:
        return None
    counts = unpack(row[0])
    shares = [c / totals[i] if totals[i] else 0.0 for i, c in enumerate(counts)]
    return [round(v, 12) for v in smooth(shares)]


def usage(store, words):
    with store.open("ngram") as db:
        by_year = dict(db.execute("SELECT year, words FROM totals"))
        totals = [by_year.get(y, 0) for y in range(START, END + 1)]
        out = [{"word": w, "values": series(db, totals, w)} for w in words]
    if out[0]["values"] is None and all(s["values"] is None for s in out):
        raise NotFound(words[0])
    return {"start": START, "end": END, "smoothing": SMOOTHING, "series": out}


def usage_query(store, query):
    word = clean(query.get("w", [""])[0])
    others = [s for s in (clean(x) for x in query.get("s", [""])[0].split("|")) if s and s != word]
    # The 1-grams hold single words: "se lever" is looked for as "lever".
    words = list(dict.fromkeys(split_pronoun(w)[1] for w in [word, *others]))[:WORDS_MAX]
    if not word or any(len(w) > WORD_MAX for w in words):
        raise BadRequest("Question invalide")
    return usage(store, words)
