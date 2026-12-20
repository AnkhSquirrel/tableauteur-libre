# Architecture

Tableauteur Libre is one Python process. It serves a static page and a JSON API, and it installs resources in
a background thread. Each installed resource is one SQLite database in the data folder, and every lookup reads
those databases, nothing else.

```mermaid
flowchart LR
    subgraph Browser
        page["web/: ES modules, no build step"]
    end
    subgraph Server["Python process (standard library only)"]
        handler["handler.py: Host check, static files, routes"]
        lookup["lookup/: read-only queries"]
        jobs["resources/jobs.py: one worker thread"]
        download["resources/download.py: the only network code"]
        build["resources/build_*.py: stream, then write in batches"]
    end
    subgraph Data["Data folder"]
        dbs[("one .sqlite3 per resource")]
        state["history.json, counts.sqlite3, sources.json, settings.json, resources/state.json"]
    end
    sources(["Official distribution points"])

    page -- "GET /api/…" --> handler --> lookup --> dbs
    page -- "PUT / PATCH / DELETE /resources" --> handler --> jobs
    jobs --> download -- "only when the user asks" --> sources
    jobs --> build --> dbs
    handler --> state
```

## Server: `tableauteur_libre/`

| Module | Role |
|---|---|
| `app.py` | Command-line and environment settings, port fallback, start-up. |
| `handler.py` | Host check, static files from `web/` (path traversal blocked, unknown extensions are a 404), gzip, routing. |
| `config.py` | Defaults, the repository URL and User-Agent, the page's security headers, MIME types. |
| `datadir.py` | Where the data folder is on each OS. |
| `history.py`, `counts.py`, `sources.py`, `settings.py` | Small state shared by every browser. Each file is written to a temporary file, then renamed. |
| `text.py` | Normalisation of lookup keys (`œ` = `oe`, accents kept). Mirrored in `web/js/util/text.js`. |

### HTTP API

`GET` never changes state and never goes to the network.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/<name>?w=…` | Lookups: `resolve`, `definition`, `conjugation`, `synonyms`, `examples`, `around`, `usage`. 503 names a missing resource; 404 means nothing found. |
| `GET` | `/api/lists/words` | The word list for suggestions, as text, with its credit. |
| `GET` | `/resources`, `/resources/estimate`, `/credits`, `/sizes` | The resource manager's state, the cost of an install, credits, disk use. |
| `GET` | `/history`, `/counts`, `/sources`, `/settings` | Shared state. |
| `PUT` | `/resources?id=…&opt=…` | Queue installs, with their dependencies and options. |
| `PATCH` | `/resources/<id>?action=…`, `/resources?action=cancel` | `cancel`, `retry`, `resume`, `update`, `check`; cancel everything. |
| `PATCH` | `/history?word=…`, `/sources`, `/settings` | Record a search, choose the order of sources, change a setting. |
| `DELETE` | `/resources/<id>`, `/history` | Remove a resource, clear the history. |

Refusals are JSON `{"error": …}`: 409 when the request cannot be done as it stands, 400 for an unknown
resource or option.

## Resources: catalog → download → build → database

- **`resources/catalog.py`** declares every resource:
  - its French name and description, the panels it feeds, its licence and attribution;
  - its files, with size and checksum;
  - its dependencies, size estimates and options, and the changes made to the data;
  - whether it is recommended: at most one per category of the Ressources window (its first panel), which
    `test_jobs.py` checks.

  [RESOURCES.md](RESOURCES.md) records how each was checked.
- **`resources/download.py`**:
  - is the only code that opens network connections;
  - streams to a `.part` file and resumes with `Range`/`If-Range`;
  - retries with backoff, checks the size, then the checksum;
  - waits a set interval between requests to the same host, sends a User-Agent naming the project, and stops
    when cancelled.
- **`resources/jobs.py`**, the `Manager`:
  - runs one worker thread, with a queue in catalog order (Lexique first);
  - keeps its state in `resources/state.json`, so a job that was running at a restart becomes `interrupted` and
    can be resumed;
  - checks free space; handles cancel, retry, resume, update, update check and removal.

  A resource is installed when `<id>.sqlite3` exists, and its `meta` table gives the version and options. Its
  `format` is the catalog's `Resource.format` when it was built: one lower than the catalog's marks a database
  built by an older version, which lacks what the lookups now read (`outdated`), and the page offers its update.
- **`resources/build.py`** is what every build shares:
  - a builder `build(ctx)` fetches its files (`ctx.fetch`), reads them as streams and writes in batches
    (`ctx.insert`), so a 1 GB board can build every resource;
  - the database is written as `<id>.sqlite3.tmp` and renamed only once the build succeeds, so a failed build
    keeps the previous version;
  - the full-text tables (`fts_kind`, `create_index`, `optimize_index`): FTS5, else FTS4, accents kept apart.

| Builder | Input | Tables |
|---|---|---|
| `build_lexique.py` | Lexique 3.83 TSV | `forms`, `words`, `homonyms`, `adverbs`, and a SymSpell index (`spellings`, `deletes`) for close spellings |
| `build_wiktionnaire.py` | wiktextract's gzipped JSON lines, read as a stream | `entries` (compressed JSON per word and part of speech), `inflections`, `links`, `auxiliaries`, `quotes` (FTS: those whose reference names a translation left out) and `quote_refs` |
| `build_thesaurus.py` | `thes_fr.dat`, read inside Grammalecte's `.oxt` | `entries` |
| `build_wolf.py` | Open Multilingual Wordnet's tab file | `lemmas` |
| `build_verbiste.py` | two XML files read from the tarball | `verbs`, `templates` |
| `build_gutenberg.py` | the catalog CSV, then each book from the mirror | `books`, `sentences` (FTS5, else FTS4), `freq` |
| `build_tatoeba.py` | the members' languages (tar.bz2), the origin of each French sentence, then the sentences (bz2), read as streams: those of native speakers first written in French | `sentences` (FTS), `info` |
| `build_ngram.py` | the six French 1-gram files, one at a time | `counts` (zlib of 220 yearly counts), `totals` |

## Lookups: `tableauteur_libre/lookup/`

All lookups are read-only connections to the installed databases.

| Module | What it answers |
|---|---|
| `words.py` | `resolve`: which entry the panels show (a verb form searches its infinitive: `suis` → `être`). Close spellings: SymSpell probes, then Damerau–Levenshtein ≤ 2. The word list. |
| `definition.py` | The Wiktionnaire's entries for the word, or for the words it is a form of. |
| `conjugation.py` | Verbiste's simple tenses. Compound tenses, passive and pronominal forms are built here, with agreement and elision. |
| `synonyms.py` | One source at a time. The closest synonyms are ranked by the number of maximal cliques (Bron–Kerbosch) of the synonym graph that hold them. Groups by sense, synset or clique; antonyms. |
| `examples.py` | Full-text search of the forms in the books, at most two sentences per book, pages of 20. |
| `quotes.py` | The same search in the Wiktionnaire's quotations, those of the last 70 years first, or in Tatoeba's sentences, those of a moderate length first; pages of 20. |
| `around.py` | Words found near the word in the books, ranked by Dunning's G² against their overall frequency; or the Wiktionnaire's derived and related words. |
| `usage.py` | Yearly share of each word, smoothed over ±3 years. |

## The page: `web/`

Vanilla ES modules, no dependencies and no build step. All URLs are relative, so the page works behind a reverse
proxy at a sub-path.

- **Flow** (`app.js`): each hash change runs a search. The page asks `api/resolve` first, then each panel asks
  its sources in order (`panel.js`, `loadPanel`) and shows the first that has the word. A panel whose resources
  are missing names them, with a button to install them.
- **Sources** (`sources/`): one module per resource, behind a small contract described in
  [`web/js/sources/README.md`](../web/js/sources/README.md). `config.js` lists the panels and their sources.
- **Panels that follow another**: Usage compares the word with Synonymes' closest words (`usage.js`); Exemples
  searches the tense chosen in Conjugaison (`examples.js`, `toc.js`). Each source of Exemples draws its sentences
  with `sources/excerpts.js`.
- **Advice**:
  - the data, with no DOM: `poor.js`, `rewrites.js`, `confusions.js`, `tenses.js`;
  - the UI: `advice-lines.js`, `advice.js`, `advice-body.js`, `tip.js`, `tense-tip.js`.

  See [ADVICE.md](ADVICE.md).
- **Resource manager**:
  - `progress.js` polls `GET /resources` every 5 seconds while a job runs;
  - `resources.js` is the install window and the home page's card; in the window, each resource stands under its
    first panel, and the other categories it serves name it on a line « Aussi », which leads to it;
  - `credits.js` is the Crédits window.
- **The rest**:
  - `settings.js`, `theme-menu.js`, `source-menu.js`, `order.js`: settings;
  - `history.js`, `home.js`, `suggest.js`, `words.js`;
  - `chart/draw.js`, the SVG chart;
  - `util/`, DOM helpers.
- **Styles**: `css/base.css` holds the theme variables, and `themes.css` the other themes. Page elements use only
  these variables, so every theme applies everywhere. `base.css` also holds the page's one typeface, `--font`:
  Arial or a font with its metrics, so the layout is the same on every system.

## Design decisions

- **Standard library only, no build step.** It runs wherever Python 3.8+ runs, Raspberry Pi included. There is
  nothing to install and no dependencies to keep up to date.
- **Offline by default.** Only `download.py` opens connections, and only for a job or an update check the user
  started. The page's Content-Security-Policy is `default-src 'self'`.
- **Requests from other sites.** A state change needs `PUT`, `PATCH` or `DELETE`. The server never answers a
  CORS preflight, so another site cannot send these methods.
- **DNS rebinding.** Requests whose `Host` is not in the allowed list get a 403.
- **Robust installs.** Downloads resume after an interruption, a build only replaces the previous database once
  it succeeds, and state files are written to a temporary file, then renamed.
- **Low memory.** Every build reads its input as a stream and writes in batches.
- **Licences.** The repository and the image ship no third-party data. Each panel credits its source, and
  Crédits lists every installed resource.

## Tests

`python3 -m unittest discover -s tests`. No test touches the network.

- `tests/fileserver.py` is a local HTTP server that serves files the tests write. It can cut a download, fail,
  or change a file's version. `test_download.py` and `test_jobs.py` use it.
- Each builder is tested on small files written for the test, in the real format, never on excerpts of the
  real data. The tests also cover its lookups and its route: `test_lexique.py`, `test_wiktionnaire.py`,
  `test_synonyms.py`, `test_verbiste.py`, `test_gutenberg.py`, `test_tatoeba.py`, `test_around.py`,
  `test_ngram.py`.
- `test_server.py` covers the HTTP layer and the shared state: Host check, static files, the page's headers and
  relative URLs, the history, counts, sources, settings, sizes, install and delete.
- CI runs the tests on Python 3.8 and 3.14, checks the syntax of every JS module, and lints with ruff.
