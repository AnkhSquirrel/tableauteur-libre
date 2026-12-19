"""What Lexique says of a word (GET /api/resolve), its close spellings when it does not know it, and the lists the
page loads once (GET /api/lists/words|homonyms|adverbs, in the text formats of web/js/words.js, homonyms.js and
adverbs.js)."""
from tableauteur_libre.config import WORD_MAX
from tableauteur_libre.lookup import BadRequest
from tableauteur_libre.resources.build_lexique import PREFIX
from tableauteur_libre.text import clean, plain, split_pronoun

CLOSE_MAX = 8  # close spellings offered
VERB = ("VER", "AUX")
CREDIT = ("# Tiré de Lexique 3.83 (Boris New, Christophe Pallier et les contributeurs), http://www.lexique.org,\n"
          "# sous licence CC BY-SA 4.0, qui couvre aussi cette liste : https://creativecommons.org/licenses/by-sa/4.0/\n")

_cache = {}  # list name -> (stamp of Lexique, text)


def distance(a, b, limit=2):
    """Damerau-Levenshtein distance (optimal string alignment) between a and b, or limit + 1 once it is past limit."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    previous2, previous = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        current = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = a[i - 1] != b[j - 1]
            current[j] = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + cost)
            if previous2 is not None and i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                current[j] = min(current[j], previous2[j - 2] + 1)
        if min(current) > limit:
            return limit + 1
        previous2, previous = previous, current
    return previous[-1]


def probes(key):
    """The keys to look up for `key`: its first PREFIX letters with up to two letters deleted (the index holds
    the spellings' own with up to one: build_lexique.deletes)."""
    start = key[:PREFIX]
    found = {start}
    edge = {start}
    for _ in range(2):
        edge = {k[:i] + k[i + 1:] for k in edge for i in range(len(k))} - found
        found |= edge
    return found - {""}


def close_spellings(db, word, limit=CLOSE_MAX):
    """The known spellings at most two edits from `word` (a letter added, left out, changed, or two swapped), the
    closest first, then the most frequent in books."""
    key = plain(word)
    keys = sorted(probes(key))
    marks = ",".join("?" * len(keys))
    rows = db.execute(
        f"SELECT s.key, s.form, s.books, s.films FROM spellings s WHERE s.id IN "
        f"(SELECT id FROM deletes WHERE key IN ({marks}))", keys).fetchall()
    found = []
    for other, form, books, films in rows:
        d = distance(key, other)
        if 0 < d <= 2:
            found.append((d, -books, -films, form))
    found.sort()
    return [form for *_, form in found[:limit]]


def readings(db, word):
    """[{lemma, pos, books}] of the spelling, the most frequent first."""
    rows = db.execute("SELECT lemma, pos, sum(books), sum(films) FROM forms WHERE key = ? GROUP BY lemma, pos "
                      "ORDER BY sum(books) DESC, sum(films) DESC, lemma", (plain(word),)).fetchall()
    return [{"lemma": lemma, "pos": pos, "books": round(books, 2), "films": round(films, 2)}
            for lemma, pos, books, films in rows]


def resolve(store, raw):
    """What the page searches for `raw`:

    - known: Lexique has it (or, for "se lever", the verb without its pronoun). An unknown word gets `close`,
      its close spellings, and the page asks nothing else.
    - entry: the word the panels show. A conjugated form searches its verb ("prit" -> "prendre", "s'enfuit" ->
      "s'enfuir", the pronoun as typed). A word that is also a noun or an adjective stays as such ("été",
      "anticipé"), by its base form ("fermée" -> "fermé"). Other words stay as typed ("actrice").
    - verb: whether the panels show a verb. verbs: those it is a form of, the most frequent first. base: the
      noun or adjective it also is. participle: a present participle first of all ("souriant", "chuchotant").
      adverb: an adverb in "-ment". lemma: Lexique's lemma of its first reading ("chevaux" -> "cheval").
    """
    word = clean(raw)
    if not word or len(word) > WORD_MAX:
        raise BadRequest("Mot invalide")
    pronoun, bare = split_pronoun(word)
    with store.open("lexique") as db:
        found = readings(db, bare)
        answer = {"word": word, "known": bool(found), "entry": word, "verb": False, "verbs": [], "base": None,
                  "participle": False, "adverb": False, "lemma": word, "pos": None, "readings": found, "close": []}
        if not found:
            answer["close"] = [pronoun + w for w in close_spellings(db, bare)]
            return answer
        homonym = db.execute("SELECT verbs, base, participle FROM homonyms WHERE key = ?", (plain(bare),)).fetchone()
        adverb = db.execute("SELECT 1 FROM adverbs WHERE key = ?", (plain(bare),)).fetchone()
        row = db.execute("SELECT form FROM spellings WHERE key = ?", (plain(bare),)).fetchone()
        spelling = pronoun + row[0] if row else None  # Lexique's spelling: "coeur" -> "cœur"
    # verb -> its uses, as a verb and as an auxiliary, in books and in films: in books alone, Lexique counts "suis"
    # a little more often as "suivre" than as "être".
    weight = {}
    for r in found:
        if r["pos"] in VERB:
            weight[r["lemma"]] = weight.get(r["lemma"], 0.0) + r["books"] + r["films"]
    verbs = sorted(weight, key=lambda v: -weight[v])
    names = sum(r["books"] + r["films"] for r in found if r["pos"] in ("NOM", "ADJ"))
    base = homonym[1] if homonym else None
    first = found[0]
    answer.update(verbs=verbs, base=base, participle=bool(homonym and homonym[2]), adverb=bool(adverb),
                  lemma=first["lemma"], pos=first["pos"], entry=spelling or word)
    if pronoun and verbs:
        answer.update(entry=pronoun + verbs[0], verb=True)
    elif verbs and base:
        answer.update(entry=base)
    elif verbs and (sum(weight.values()) >= names or not names):
        answer.update(entry=verbs[0], verb=True)
    return answer


def resolve_query(store, query):
    return resolve(store, query.get("w", [""])[0])


def _cached(store, name, make):
    stamp = store.stamp("lexique")
    hit = _cache.get(name)
    if hit and hit[0] == stamp:
        return hit[1]
    with store.open("lexique") as db:
        text = make(db)
    _cache[name] = (stamp, text)
    return text


def word_list(store):
    """The base forms, one per line, the most frequent in books first."""
    return _cached(store, "words", lambda db: (
        "# Mots proposés par la recherche, les plus fréquents dans les livres d'abord.\n" + CREDIT
        + "".join(w + "\n" for (w,) in db.execute("SELECT word FROM words ORDER BY rank"))))


def homonym_list(store):
    """Lines "spelling<TAB>verbs<TAB>base<TAB>p", as web/js/homonyms.js reads them."""
    def make(db):
        lines = []
        for form, verbs, base, participle in db.execute("SELECT form, verbs, base, participle FROM homonyms ORDER BY key"):
            lines.append("\t".join([form, verbs, base or "", "p" if participle else ""]).rstrip("\t") + "\n")
        return ("# Formes à deux lectures : la forme, ses verbes, le nom ou l'adjectif qu'elle est aussi, « p » pour un\n"
                "# participe présent avant tout.\n" + CREDIT + "".join(lines))
    return _cached(store, "homonyms", make)


def adverb_list(store):
    return _cached(store, "adverbs", lambda db: (
        "# Adverbes en « -ment ».\n" + CREDIT
        + "".join(f + "\n" for (f,) in db.execute("SELECT form FROM adverbs ORDER BY key"))))
