# CLAUDE.md

Tableauteur Libre is a local web page for writers of French that shows a word from several angles at once
(definition, words found near it, synonyms, conjugation, examples from novels, usage over time). Every source
is data under a free licence that the user downloads from inside the app, and everything runs on the user's
own machine. It succeeds Tableauteur (a private project that scraped websites): this one never scrapes.

## Run

```sh
python3 server.py              # opens http://127.0.0.1:8000
python3 -m tableauteur_libre --no-browser --data /tmp/tl-data
# on a network:
TABLEAUTEUR_LIBRE_HOST=0.0.0.0 TABLEAUTEUR_LIBRE_ALLOWED_HOSTS=raspberrypi.local python3 -m tableauteur_libre
python3 -m unittest discover -s tests
docker build -t tableauteur-libre .   # the image: code only, data in the /data volume
docker compose up -d                  # compose.yaml, settings in .env (TABLEAUTEUR_LIBRE_IMAGE=tableauteur-libre)
```

Settings (`--host`, `--port`, `--allowed-hosts`, `--data`, or `TABLEAUTEUR_LIBRE_HOST`, `…_PORT`,
`…_ALLOWED_HOSTS`, `…_DATA`) are documented in `tableauteur_libre/app.py`. Python changes need a server
restart; files in `web/` are read on every request (`Cache-Control: no-store`), so a browser reload is enough.

## Layout

- `README.md`: for users: what the page shows, how to run it, each resource with its licence and sizes, Docker
  and the Pi, the licences. Update it with the catalog, the settings or the panels.
- `LICENSE`: the AGPL-3.0 text, from gnu.org, unchanged.
- `Dockerfile` (python alpine; the last stage has no `RUN`, so the ARM images build without emulation; `/data`,
  owned by user 1000, comes from a stage run on the build platform; stops on SIGINT, which Python as process 1 does
  not ignore; a health check asks the page on 127.0.0.1), `.dockerignore` (everything but `LICENSE`, `server.py`,
  `tableauteur_libre/`, `web/`), `compose.yaml` (any machine with Docker, a Raspberry Pi for one: allowed hosts,
  port, image and data folder from a `.env` beside it, the rest in a `compose.override.yaml` (a proxy's network:
  `network_mode`), both git-ignored, so the file is replaced as it is; Docker's default bridge (`network_mode:
  bridge`), so Compose creates no network; read-only root with `/tmp` in memory for SQLite's temporary files, no
  capabilities, `no-new-privileges`, logs capped).
- `.github/workflows/image.yml`: the tests on Python 3.8 and 3.14 (in `python:*-slim` containers), the syntax of
  each JS module, then, on a push to `main` or a `v*` tag, the image for amd64, arm64 and arm/v7 on
  `ghcr.io/<owner>/tableauteur-libre` (`latest`, the version, the commit).
- `docs/RESOURCES.md`: the resources checked before they went into the catalog (URL, size, checksum, format,
  licence, terms for automated clients), and those left out, with the reason. Update it with any change to
  the catalog.
- `docs/ADVICE.md`: the advice (the lines above Définition, the bubbles, the tenses, the répertoire): the rules
  its texts follow, the public-domain books they quote, what each file holds.
- `server.py`: entry point only; calls `tableauteur_libre.app.main`.
- `tableauteur_libre/config.py`: defaults, `REPOSITORY` and `USER_AGENT` (sent with every download),
  `PAGE_HEADERS` (the page's Content-Security-Policy), `WORD_MAX`, `HISTORY_MAX`, MIME types for `web/`.
- `tableauteur_libre/datadir.py`: the data folder (`--data`; by default `$XDG_DATA_HOME/tableauteur-libre`,
  `%LOCALAPPDATA%\tableauteur-libre`, `~/Library/Application Support/tableauteur-libre`).
- `tableauteur_libre/history.py` (`history.json`), `counts.py` (`counts.sqlite3`), `sources.py`
  (`sources.json`: the order of each panel's sources and those switched off; the server only knows them as
  names), `settings.py` (`settings.json`: `keep_downloads`): one for all browsers, in the data folder,
  each written to a temporary file then renamed. Clearing the history leaves the counts.
- `tableauteur_libre/disk.py`: `disk_size`, disk blocks like `du`.
- `tableauteur_libre/resources/`: the resource manager.
  - `catalog.py`: every resource (id, French name and description, panels, licence, attribution, files with
    size and checksum, dependencies, estimates, options, changes made). Change it with `docs/RESOURCES.md`.
  - `download.py`: the only code that goes on the network. Streams to `.part`, resumes with Range/If-Range,
    retries with backoff, checks size then checksum, cancels on an Event, waits `interval` per host, sends
    `USER_AGENT`; `head()` for update checks.
  - `build.py`: what builds share. A builder `build(ctx)` asks for its files (`ctx.fetch`), writes into
    `ctx.db` in batches (`ctx.insert`), reports progress; the database is built as `<id>.sqlite3.tmp`, gets a
    `meta` table, then replaces the old one; downloads are deleted unless `keep_downloads`. `open_ro` for lookups.
  - `jobs.py`: `Manager`, one worker thread, the queue in catalog order (Lexique first), `resources/state.json`
    (a job running at a restart becomes `interrupted`), free-space check, cancel, retry, resume, update, check,
    remove, sizes, credits; `cancel_all` stops and forgets every job with its downloads (the installed stay);
    forgetting a job also deletes the database a build stopped with the server left half written
    (`build.leftovers`). The catalog's `minutes` only weigh the overall progress: no time is shown. Installed =
    `<id>.sqlite3` exists; its version and options come from `meta`.
  - `builders.py`: id -> build function.
  - `build_lexique.py`: Lexique 3.83 -> `forms` (every row, `oe` written `œ`), `spellings` and `deletes` (a
    SymSpell index: first 7 letters, one deleted), `words` (base forms by book frequency), `homonyms` (also a
    noun or adjective, several verbs, or a present participle first of all), `adverbs` (`-ment`, adverb in at
    least half its uses).
  - `build_wiktionnaire.py`: wiktextract's gzipped JSON lines, read as a stream, French entries only ->
    `entries` (one compressed JSON per word and part of speech, without translations, categories, audio,
    anagrams or conjugation tables), `inflections` (entries that are only a form: one row each), `links`
    (synonyms, antonyms, with their sense), `auxiliaries` (from the compound infinitive: "avoir pris").
  - `build_thesaurus.py`: `thes_fr.dat` read inside Grammalecte's `.oxt` (a zip; the fallback is the plain
    file) -> `entries` (one row per meaning line: key, word, part of speech, synonyms as JSON; `plier(se)`
    written `se plier`). `build_wolf.py`: OMW's tab file -> `lemmas` (synset, word, key, part of speech).
  - `build_verbiste.py`: two XML files read from Verbiste's tarball (no extraction to disk) -> `verbs` (key,
    template, aspirate h) and `templates` (endings per mood, tense and person, as JSON).
  - `build_gutenberg.py`: the catalog chooses the books (French texts; every person who adds text dead at
    least 71 years ago; no translator, no "Translations into", erotic, dictionary, Bible…; "Romans" by shelves
    and subjects; `max_books` takes the first by number), each text from the mirror (`ctx.fetch(quiet=True,
    gzip=True)`, 2 s apart; kept until the build succeeds, so a resumed job skips them; five failures in a row
    stop it). Header and licence stripped, paragraphs (headings, tables of contents, bracketed notes dropped;
    `--` becomes a dash), sentences of 30 to 600 characters; a text without accents is left out. -> `books`,
    `sentences` (FTS5, else FTS4, `remove_diacritics 0`; rowid = book << 20 | n), `freq` (Lexique's forms).
  - `build_ngram.py`: the totals, then the six 1-gram files one at a time (read as a gzip stream, deleted once
    read; what each gave saved as `<file>.counts.gz` so a resumed job skips it; a fresh one drops it): Lexique's
    forms only, capitals merged, tagged n-grams (`_NOUN`) left out -> `counts` (key -> zlib of 220 uint32,
    1800-2019, merged across files) and `totals`.
  - Resources without a builder show as "bientôt" (`available: false`) and cannot be queued.
- `tableauteur_libre/lookup/`: the page's questions, from the installed databases only (read-only).
  `__init__.py`: `Store`, and `Missing` (503, with the resource to install), `NotFound` (404), `BadRequest`
  (400). `words.py`: `resolve` (entry the panels show: a verb form searches its infinitive, ranked by books and
  films together, so `suis` -> `être`; a word that is also a noun or adjective stays as such; pronoun kept),
  close spellings (probes with up to two deletions, then Damerau-Levenshtein <= 2), and the words list; a
  word Lexique lacks is known if the Wiktionnaire has it (`pomme de terre`). `definition.py`: the
  Wiktionnaire's entries (the word's, else those of the words it is a form of; for `se lever`, then `lever`;
  other capitals last), with the link to the page. `labels.py`: French names for wiktextract's English tags
  and topics. `conjugation.py`: Verbiste's simple tenses, and the compound tenses, passive and pronominal
  forms built here with agreement and elision (`j'`, `m'`, `qu'il`; none before an aspirate h); auxiliary
  from the Wiktionnaire's tables, else the lists `ETRE` and `BOTH`; passive for avoir-verbs with every person,
  unless the Wiktionnaire says intransitive only (it does not tag every transitive verb). `synonyms.py`: one
  source at a time (thesaurus, Wiktionnaire's `links`, WOLF's synsets); the closest ranked by the number of
  maximal cliques (Bron–Kerbosch with a pivot, iterative) of the synonyms' graph around the word holding each,
  ties by book frequency; groups by sense (Wiktionnaire), synset (WOLF) or largest cliques (thesaurus);
  antonyms from the Wiktionnaire; a form the source lacks asks its lemma (`maisons` -> `maison`).
  `examples.py`: each form an FTS phrase (`cœur` also `coeur`), at most two sentences per book (those nearest
  160 characters among four spread over its matches), books in an order fixed by the word, 20 per page, the
  forms marked (code points), "Romans" only when the books are not all novels. `around.py`: Mots associés
  (up to 2,000 sentences spread over those holding a form of the lemma, ±5 words, grouped by lemma, nouns,
  adjectives, verbs but the auxiliaries and "-ment" adverbs, ranked by Dunning's G² against `freq`), or the
  Wiktionnaire's dérivés and apparentés (the lemma's for a form); both with its etymology. `usage.py`: each
  word's count over the year's total, smoothed ±3 years (the 1-grams have single words: `se lever` -> `lever`).
- `tableauteur_libre/text.py`: `ligatures`, `plain` (lookup key: `œ` = `oe`, accents count), `clean`,
  `split_pronoun`; mirrored in `web/js/util/text.js`.
- `tableauteur_libre/handler.py`: Host check, static files from `web/` (path traversal blocked, unknown
  extensions 404), gzip; `GET /history`, `/counts`, `/sources`, `/settings`, `/sizes`, `/resources`,
  `/resources/estimate?id=…&opt=…`, `/credits`; `PATCH /history?word=…` (a search: first in the history and one
  more in the counts; `&verb=0|1` gives its colour), `PATCH /sources?panel=…&order=…&off=…`,
  `PATCH /settings?name=…&value=0|1`, `PATCH /resources/<id>?action=cancel|retry|resume|update|check`,
  `PATCH /resources?action=cancel` (all);
  `PUT /resources?id=…&opt=<id>.<name>=<value>`; `DELETE /history`, `DELETE /resources/<id>`. Refusals are JSON
  `{"error": …}` (409, or 400 for an unknown resource or option). `GET /api/<name>?…` (lookup/: `resolve?w=`,
  `definition?w=`, `conjugation?w=`, `synonyms?w=&source=&lemma=`, `examples?w=&f=form|form&romans=0|1&offset=`,
  `around?w=&source=gutenberg|wiktionnaire&lemma=`, `usage?w=&s=synonym|synonym`)
  and `GET /api/lists/words` (text, a `#` header with the credit).
- `tableauteur_libre/app.py`: argparse + env settings, port fallback, start-up.
- `web/`: the page, vanilla ES modules, relative URLs; no fixed colour outside the theme variables.
  - `index.html`: the header (search box, history, the job badge, the répertoire's book, the settings menu),
    the Répertoire de conseils, Ressources and Crédits windows (popovers), `main#panels`, `section#home`.
    `js/theme.js` is a plain script, run before the page is drawn.
  - `css/base.css` (the light theme's variables, the series of Usage, header, menu, the levels of the poor words,
    the répertoire), `themes.css` (the other themes), `panel.css` (panels, messages, "Installer" button, footer
    credit, folded strip, the lines above Définition, the "?" badges and their bubbles), `content.css` (what
    the panels draw), `chart.css` (Usage), `home.css`, `resources.css` (windows, manager, progress bars, job
    badge, credits, home card), `responsive.css` (narrow screens, loaded last).
  - `js/app.js`: entry point; places the panels, runs a search on each hash change: `resolve` first (a
    verb's form searches its verb, an unknown word gets close spellings and is not counted), then each panel,
    or its missing resources; searches again when the installed set changes.
  - `js/api.js`: every request to the server. `config.js`: the panels, their sources and the resources that
    feed each. `panel.js`: a panel's header, body, footer (source, page link, licence), messages; `loadPanel`
    asks its installed sources in order and shows the first that has the word, the header's button asks the
    next; `showMissing` names the resources, opens the manager on them.
  - `js/sources/`: what fills the panels, one file per resource (contract in `README.md`): `wiktionnaire.js`
    (Définition: senses, labels, examples with their reference, forms leading to their word), `verbiste.js`
    (Conjugaison: a card per tense, by voice and mood, and the shortcuts), `thesaurus.js`, `wolf.js` and
    `wiktionnaire.js` again (Synonymes, drawn by `synonym-list.js`: the closest with bars when their scores
    differ, then by meaning, then the antonyms; a word searches it), `gutenberg.js` (Exemples: the tense or the
    word, "Romans | Tout" when both exist, excerpts with the form in bold, author, title and ↗, "Plus
    d'exemples"), `around.js` (Autour du mot: the associated words with bars, or the derived and related words;
    the etymology under both, credited to the Wiktionnaire when Gutenberg is the panel's source), `ngram.js`
    (Usage: the legend, whose synonyms search their word, and the chart).
  - `js/chart/draw.js`: the chart, ported from Tableauteur: SVG axes, a line per word (the word's thick, named, on
    top), a tooltip on hover; colours from the theme (`--s1`…`--s6`), set as styles.
  - `js/usage.js`: Usage follows Synonymes: after its load, and on its header's button, the word against the
    first five of the ranking of the source shown.
  - `js/examples.js`: Exemples follows Conjugaison: it waits for its load, then searches the forms of the tense
    it opens on, and again on each tense clicked (`conj.onPick`); the word itself for any other word.
  - `js/toc.js`: the shortcuts above a panel (a source's `toc(data)`): voice switch, a block per mood, opens
    on the tense last clicked or the panel's `focus` (Conjugaison: passé simple), tells `p.onPick`; the current
    tense has a "?" (`tense-tip.js`) with its uses.
  - The advice, all in the page (`docs/ADVICE.md`): `advice-lines.js` (the lines above Définition: paronyms,
    criticised use, present participle, adverb in "-ment", poor word; from resolve's answer), `advice.js` (the
    Répertoire de conseils: tabs, none open at first, filter, a `<details>` per piece), `advice-body.js` (a
    bubble's text, the same in both), `tip.js` (a "?" badge and its bubble, a popover, in the body or in a given
    popover), `tense-tip.js`; the data, no DOM: `poor.js` (the poor words, three levels), `rewrites.js` (how to do without each, the participle, the adverb; Albalat's and
    Flaubert's corrections quoted), `confusions.js` (paronyms, criticised uses: no critic named), `tenses.js`
    (the uses of each tense, by the shortcuts' ids).
  - `js/progress.js`: `GET /resources`, polled every 5 seconds while a job runs; the header's badge; `bar()`;
    `panelOf` (a resource's category: its first panel). `resources.js`: the manager (a folding section per
    category, on the fold its name and what those ticked weigh to download; a resource's name unfolds the
    description, licence and sizes; ticks with dependencies (Lexique, indispensable, always ticked and locked),
    options, actions, "Tout annuler"; "Tout décocher", "Tout cocher" and "Cocher les recommandées"; the
    confirmation, drawn the same way, with the licences (their names only), sizes and free space), and the home
    page's card (one sentence and "Installer les ressources", which opens the manager with the recommended set
    ticked, or the jobs and "Tout annuler").
    `credits.js`: the Crédits window (the app and the AGPL, each installed resource, the public-domain note).
  - `js/settings.js` (menu: Thème, Sources, Ressources, Stockage: sizes under each category, the files downloaded
    and "?" on keeping them; Crédits), `theme-menu.js`, `source-menu.js`
    and `order.js` (each panel's sources: order and off, from `/sources`).
  - `js/history.js` (the shared history and counts; a poor word has a "~"), `home.js` (statistics with the
    share of poor words and their ranking, history, the resource card),
    `suggest.js` and `words.js` (suggestions: the history, then `api/lists/words`), `nav.js` (the hash),
    `state.js`, `util/` (`ui.js` DOM builders and `emphasised`, `ranking.js` the bars of Synonymes and Autour du
    mot, `text.js`, `storage.js` localStorage under `tableauteur-libre.`).
- `tests/test_server.py`: the server, with `unittest`; nothing goes on the network.
- `tests/fileserver.py`: a local `http.server` serving files the tests write, which can cut a download, fail
  or change a file's version. `tests/test_download.py` (resume, If-Range, checksum, size, backoff, cancel,
  interval, HEAD) and `tests/test_jobs.py` (dependencies, options, failed build keeps the old database,
  restart -> interrupted, cancel, delete, free space, update check) use it.
- `tests/test_lexique.py`: the Lexique build and the word lookups, on rows written for the tests.
- `tests/test_wiktionnaire.py`: the Wiktionnaire build, Définition and the headword fallback, on entries
  written for the tests in wiktextract's format.
- `tests/test_synonyms.py`: the thesaurus and WOLF builds, the cliques (against brute force), the groups, the
  three sources and the route, on files written for the tests.
- `tests/test_around.py`: G², the associated words (a word near the word only, one near it and everywhere
  else, auxiliaries), the derived words, the etymology and the lemma's fallback, the route.
- `tests/test_ngram.py`: the Ngram build (capitals merged across files, tags and other words left out, years
  outside the range, a resumed job skipping the files read, a fresh one not), Usage (shares, smoothing), route.
- `tests/test_gutenberg.py`: the choice of books (dates, roles, subjects, "Romans"), the texts cut into
  sentences, the build with books that fail, Exemples (tenses, accents, ligatures, novels, pages), the route.
- `tests/test_verbiste.py`: the Verbiste build and the conjugations (compound tenses, passive, pronominal,
  elision, agreement, defective verbs, auxiliaries from the Wiktionnaire), on templates written for the tests.

## Constraints

- **Authorised sources only.** A resource is used only if its licence allows downloading and using it
  locally. It is fetched from its official distribution point (a dump, a release file, a documented download
  endpoint), following the site's rules for automated clients (rate, a User-Agent naming the app and its
  repository). Never scrape an HTML page. If a licence or the terms of use are unclear, leave the resource out
  and ask. Ask the maintainer before any choice with legal consequences.
- Nothing may come from the sites the old project scraped (Larousse, Le Robert, Académie française, CNRTL,
  CRISCO, Bescherelle, Google Ngram's JSON): no text, CSS, word list or example.
- **The repository ships no third-party data.** Each instance downloads and builds its own copy. If an image or
  release ever bundles data, follow that data's licence in full (credit, licence text, share-alike, the source
  of GPL data).
- **Offline by default.** The server goes on the network only when the user starts a download or an update
  check in the resource manager. A search never leaves the machine; the page loads nothing from outside (CSP
  `default-src 'self'`). A ↗ link to a source's own page, clicked by the user, is the only way out.
- **Credit everywhere.** Each panel names its source and licence in its footer; "Crédits" lists every
  installed resource (authors, licence with a link, version or date, changes made).
- **Books in the public domain in France**: all authors died in or before the current year minus 71. A book
  whose authors' death years are unknown is left out. The UI says that the rule ignores France's wartime
  extensions.
- Code licence: AGPL-3.0-or-later.
- Python 3.8+, standard library only. Vanilla JavaScript ES modules, no build step, no dependencies,
  relative URLs (the page works behind a reverse proxy at a sub-path).
- No browser automation in the repository, the image or CI (no Playwright, Puppeteer, Selenium).
- UI text in French; code, comments and docs in English. The name is **Tableauteur Libre** everywhere: UI,
  logs, docs, package `tableauteur_libre`, env vars `TABLEAUTEUR_LIBRE_*`, folder `tableauteur-libre`.
- No fixed colour in the page's own elements: only the CSS variables of `base.css`, so every theme works.
- The page's texts say what things are, not how the app works: a resource's description describes the resource
  (no files read one by one, no comparison with other sources, no install time), a licence shows its name and
  link only. Legal notices stay (the public-domain rule, the changes CC BY-SA asks to state).
- Endpoints that change state use PUT, PATCH or DELETE, never GET or POST: the server grants no CORS
  preflight, so another site cannot send them. Keep the Host check against DNS rebinding.
- Tests never use the network. The downloader is tested against a local `http.server` serving small fixtures
  written for the tests, never excerpts of the real resources.

## Check a change

- `python3 -m unittest discover -s tests`.
- On each changed JS file, `node --input-type=module --check < file.js` (without the `<`, `node --check`
  misses the errors of an ES module).
- After a change to the Dockerfile, `.dockerignore`, `compose.yaml` or what the server reads or writes: `docker
  build`, then `compose.yaml` from a scratch folder with a `.env` (`TABLEAUTEUR_LIBRE_IMAGE=tableauteur-libre`, another
  port, `-p` another project name) on an empty volume: the page, `Hôte refusé` for another host, `healthy`, Lexique
  installed under the read-only root, `docker compose stop` in under a second (a download stopped shows as
  interrupted). Also `docker buildx build --platform linux/arm64,linux/arm/v7 .`.
- Run the server on an empty `--data` folder: the home page offers "Installer les ressources" (the manager with
  the recommended set ticked; "Tout décocher" leaves only Lexique, ticked and locked, then is greyed; "Tout cocher" ticks every resource, then is greyed; each category weighs those ticked, with their options); a search names Lexique in Définition. Install Lexique from the manager (cancel, resume; "Tout annuler" from the home card and the window: back to the
  welcome card, `downloads/` empty), then
  search `prit` (-> `prendre`, a verb in the history), `suis` (-> `être`), `fermée`, `chuchotant`, `lentement`,
  `maisson` (close spellings, not counted), `coeur` (-> `cœur`); suggestions `sil`, `evan`, `coeur`. With the
  Wiktionnaire: `maison` (senses, examples, ↗), `maisons` (-> "Pluriel de maison"), `pomme de terre`,
  `se lever`, `été`. With Verbiste: Conjugaison opens on the passé simple; `prendre` (both voices: the tense
  stays), `se lever` (`je me suis levé`), `s'enfuit` (`nous nous sommes enfuis`), `aller` (être), `haïr`,
  `pleuvoir`; `maison`, `été` and `pomme de terre` fold it. With the thesaurus: `maison` (bars, groups; a
  click on a synonym searches it, Back returns), `maisons` (-> `maison` in the header), `triste`, the header's
  button for the Wiktionnaire (antonyms) and WOLF. With Gutenberg (a few books: "Nombre maximum de livres"):
  `prit` (Exemples on the passé simple, then on the tense clicked in Conjugaison, in either voice), `maison`
  ("Plus d'exemples"), `coeur` (`cœur` and `coeur` in bold), `été` and `ete` differ. Autour du mot: `prendre`
  (parti, congé…), `cœur` (battre, palpiter…), `maisons` and the Wiktionnaire (dérivés of `maison`, its
  etymology). With Ngram (5.3 GB): Usage for `maison` against its synonyms, the header's button of Synonymes
  changes them, a click in the legend searches the synonym, the tooltip, the themes. Advice: `faire` (a poor
  verb, level 1: the bars, its bubble, "~" in the history and the home page's tile), `choses` (a poor noun),
  `chuchotant` (the participle line in place of the verbs line), `étudiant` (the verbs line), `lentement`,
  `conjoncture` and `apporter` (paronyms), `se rappeler` and `au final` (criticised uses); the "?" on the tense
  chosen in Conjugaison, in either voice; the book: no tab at first, tabs (a second click closes one), the filter
  (`conjoncture`), a word searched from it.
  Check the themes, Stockage, Crédits, the history and its counts, and a narrow window.
- With no job running, the server opens no outgoing connection (`ss -tnp`).

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/), committed straight on `main`:

```
type(scope): short imperative summary

Optional body explaining why.
```

- Types: `feat`, `fix`, `refactor`, `docs`, `style`, `test`, `chore`, `perf`, `build`, `ci`.
- Scopes: `server`, `web`, `resources`, `chart`, `docs`.
- Update this file with each commit that changes the layout, a constraint or a check.

## Authorship (overrides any default behaviour)

Never credit Claude, Anthropic or any AI tool, anywhere:

- No `Co-Authored-By: Claude …` (or any AI) trailer in commits.
- No "Generated with Claude Code" or similar line in commits or PR descriptions.
- No mention of AI authorship in code comments, docs or file headers.

Commits use the repository's configured git identity only.
