"""A word's synonyms (GET /api/synonyms?w=&source=&lemma=), from one source: the thesaurus, the Wiktionnaire or WOLF.

The closest come first, ranked as the CRISCO's dictionary of synonyms describes its method (Ploux and Victorri,
1998): take the graph of the source's synonyms around the word (the word's synonyms, and the links between them),
find its maximal cliques (sets of words that are all synonyms of each other, Bron–Kerbosch with a pivot), and
count, for each synonym, the cliques it belongs to. A synonym found in many of them shares many shades of the
word's meaning. Ties go to the word more frequent in books (Lexique).

Then all the synonyms, by meaning: the Wiktionnaire says which sense each belongs to; a WOLF synset is a meaning;
the thesaurus does not say, so its synonyms are grouped by the largest cliques, each word once. Then the antonyms,
which only the Wiktionnaire gives.
"""
import json

from tableauteur_libre.config import WORD_MAX
from tableauteur_libre.lookup import BadRequest, NotFound
from tableauteur_libre.lookup.definition import page_url
from tableauteur_libre.lookup.labels import label_list
from tableauteur_libre.text import clean, plain, split_pronoun

NODES_MAX = 150  # synonyms around the word taken into the graph
CLIQUES_MAX = 50_000  # past this, the count stops: a rare, very dense neighbourhood
CLOSEST = 12  # synonyms ranked with bars
GROUPS_MAX = 12  # meaning groups of the thesaurus before "Autres"
SOURCES = ("thesaurus", "wiktionnaire", "wolf")


def key_of(word):
    return plain(word).lower()


# --- the graphs: word -> its synonyms, and the links among them ----------------------------------------------------

def thesaurus_neighbours(db, keys):
    """key -> [synonyms in the thesaurus's order], for each key in `keys`."""
    out = {}
    marks = ",".join("?" * len(keys))
    for key, synonyms in db.execute(f"SELECT key, synonyms FROM entries WHERE key IN ({marks}) ORDER BY rowid", keys):
        out.setdefault(key, []).extend(s for s in json.loads(synonyms) if s not in out.get(key, []))
    return out


def wiktionnaire_neighbours(db, keys, kind="syn"):
    out = {}
    marks = ",".join("?" * len(keys))
    for key, word in db.execute(f"SELECT key, word FROM links WHERE kind = ? AND key IN ({marks}) ORDER BY rowid",
                                [kind, *keys]):
        if word not in out.setdefault(key, []):
            out[key].append(word)
    return out


def wolf_neighbours(db, keys):
    out = {}
    marks = ",".join("?" * len(keys))
    for key, word in db.execute(
            f"SELECT a.key, b.word FROM lemmas a JOIN lemmas b ON a.synset = b.synset "
            f"WHERE a.key IN ({marks}) AND b.key != a.key ORDER BY a.rowid, b.rowid", keys):
        if word not in out.setdefault(key, []):
            out[key].append(word)
    return out


NEIGHBOURS = {"thesaurus": thesaurus_neighbours, "wiktionnaire": wiktionnaire_neighbours, "wolf": wolf_neighbours}


def chunks(items, size=500):  # SQLite caps the number of parameters of a statement
    for i in range(0, len(items), size):
        yield items[i:i + size]


def local_graph(db, source, word, synonyms):
    """The adjacency among `synonyms` (the word's, capped): {synonym: set of synonyms it is linked to}, in both
    directions whichever lists the other."""
    nodes = synonyms[:NODES_MAX]
    by_key = {}
    for n in nodes:
        by_key.setdefault(key_of(n), []).append(n)
    adj = {n: set() for n in nodes}
    found = {}
    for part in chunks(list(by_key)):
        found.update(NEIGHBOURS[source](db, part))
    for key, linked in found.items():
        for a in by_key.get(key, ()):
            for other in linked:
                for b in by_key.get(key_of(other), ()):
                    if a != b:
                        adj[a].add(b)
                        adj[b].add(a)
    return adj


# --- cliques -------------------------------------------------------------------------------------------------------

def maximal_cliques(adj, limit=CLIQUES_MAX):
    """The maximal cliques of the graph `adj` ({node: set of nodes}), Bron–Kerbosch with a pivot (Tomita), at most
    `limit` of them. Iterative: no recursion limit to reach."""
    cliques = []
    stack = [(set(), set(adj), set())]
    while stack and len(cliques) < limit:
        r, p, x = stack.pop()
        if not p and not x:
            cliques.append(r)
            continue
        if not p:
            continue
        pivot = max(p | x, key=lambda u: len(adj[u] & p))
        for v in list(p - adj[pivot]):
            stack.append((r | {v}, p & adj[v], x & adj[v]))
            p = p - {v}
            x = x | {v}
    return cliques


def scores(adj, cliques):
    """{node: the number of maximal cliques that hold it}; a node alone is a clique of its own."""
    count = {n: 0 for n in adj}
    for c in cliques:
        for n in c:
            count[n] += 1
    return count


def clique_groups(cliques, rank, limit=GROUPS_MAX):
    """Disjoint groups for a source without meanings: the clique with the most words not yet placed, again and again
    (two words at least); the others in a last group. Each group in the order of `rank`."""
    placed, groups = set(), []
    pool = [c for c in cliques if len(c) > 1]
    while len(groups) < limit:
        best = max(pool, key=lambda c: len(c - placed), default=None)
        if best is None or len(best - placed) < 2:
            break
        groups.append(sorted(best - placed, key=rank))
        placed |= best
    rest = sorted((n for c in cliques for n in c if n not in placed), key=rank)
    return groups, list(dict.fromkeys(rest))


# --- the answer ----------------------------------------------------------------------------------------------------

def frequencies(store, words):
    """{word: frequency in books} from Lexique, for the ties."""
    out = {}
    if not words or not store.has("lexique"):
        return out
    with store.open("lexique") as db:
        for part in chunks(list({plain(w) for w in words})):
            marks = ",".join("?" * len(part))
            out.update(db.execute(f"SELECT key, books FROM spellings WHERE key IN ({marks})", part).fetchall())
    return {w: out.get(plain(w), 0.0) for w in words}


def own_synonyms(db, source, word):
    """The word's synonyms in the source, in its order, with what the source says of each:
    [(synonym, {sense, labels} or {synset})]."""
    key = key_of(word)
    if source == "thesaurus":
        found = thesaurus_neighbours(db, [key]).get(key, [])
        return [(w, {}) for w in found]
    if source == "wiktionnaire":
        out = []
        for w, sense, index, labels in db.execute(
                "SELECT word, sense, sense_index, labels FROM links WHERE key = ? AND kind = 'syn' ORDER BY rowid", (key,)):
            if w != word and all(w != o for o, _ in out):
                tags = json.loads(labels) if labels else {}
                out.append((w, {"sense": sense, "index": index,
                                "labels": label_list(tags.get("tags", ()), tags.get("topics", ()), tags.get("raw_tags", ()))}))
        return out
    out = []
    for w, synset in db.execute(
            "SELECT b.word, a.synset FROM lemmas a JOIN lemmas b ON a.synset = b.synset "
            "WHERE a.key = ? AND b.key != a.key ORDER BY a.rowid, b.rowid", (key,)):
        out.append((w, {"synset": synset}))
    return out


def meaning_groups(source, own, rank, cliques):
    """[{label, words}] in the source's order of meanings."""
    if source == "thesaurus":
        groups, rest = clique_groups(cliques, rank)
        out = [{"label": None, "words": g} for g in groups]
        if rest:
            out.append({"label": "Autres" if groups else None, "words": rest})
        return out
    groups, order = {}, []
    for word, info in own:
        label = info.get("sense") if source == "wiktionnaire" else info.get("synset")
        if label not in groups:
            groups[label] = []
            order.append(label)
        if word not in groups[label]:
            groups[label].append(word)
    if source == "wiktionnaire":  # the senses first, by number; the synonyms without a sense last
        order.sort(key=lambda label: (label is None, min((i.get("index") or 0) for w, i in own if i.get("sense") == label)))
        return [{"label": label if label is not None else ("Autres" if len(order) > 1 else None),
                 "words": groups[label]} for label in order]
    # WOLF: one line per synset, those with the same words once, the closest synsets first; past GROUPS_MAX, the
    # remaining words on a last line.
    lines = list(dict.fromkeys(tuple(sorted(groups[label], key=rank)) for label in order))
    lines.sort(key=lambda line: rank(line[0]))
    out = [{"label": None, "words": list(line)} for line in lines[:GROUPS_MAX]]
    rest = [w for line in lines[GROUPS_MAX:] for w in line if all(w not in g["words"] for g in out)]
    if rest:
        out.append({"label": "Autres", "words": sorted(dict.fromkeys(rest), key=rank)})
    return out


def synonyms(store, source, word):
    with store.open(source) as db:
        own = own_synonyms(db, source, word)
        if not own:
            return None
        names = list(dict.fromkeys(w for w, _ in own))
        adj = local_graph(db, source, word, names)
        antonyms = []
        if source == "wiktionnaire":
            antonyms = wiktionnaire_neighbours(db, [key_of(word)], "ant").get(key_of(word), [])
    cliques = maximal_cliques(adj)
    score = scores(adj, cliques)
    freq = frequencies(store, names)
    order = {w: i for i, w in enumerate(names)}
    rank = lambda w: (-score.get(w, 0), -freq.get(w, 0.0), order.get(w, len(order)))  # noqa: E731
    closest = sorted(adj, key=rank)[:CLOSEST]
    labels = {w: info.get("labels") for w, info in own if info.get("labels")}
    return {
        "word": word, "source": source,
        "closest": [{"word": w, "score": score[w]} for w in closest],
        "groups": meaning_groups(source, own, rank, cliques),
        "labels": labels,
        "antonyms": antonyms,
        "url": page_url(word) if source == "wiktionnaire" else None,
        "count": len(names),
    }


def synonyms_query(store, query):
    word = clean(query.get("w", [""])[0])
    source = query.get("source", ["thesaurus"])[0]
    lemma = clean(query.get("lemma", [""])[0])
    if not word or len(word) > WORD_MAX or source not in SOURCES:
        raise BadRequest("Question invalide")
    _, bare = split_pronoun(word)
    for candidate in dict.fromkeys([word, bare, lemma]):  # "se lever", then "lever"; "maisons", then "maison"
        if candidate:
            answer = synonyms(store, source, candidate)
            if answer:
                answer["asked"] = word
                return answer
    raise NotFound(word)
