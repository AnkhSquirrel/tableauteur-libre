# CLAUDE.md

Tableauteur Libre is a local web page for writers of French that shows a word from several angles at once
(definition, words found near it, synonyms, conjugation, examples from novels, usage over time). Every source
is data under a free licence that the user downloads from inside the app, and everything runs on the user's
own machine. It succeeds Tableauteur (a private project that scraped websites): this one never scrapes.

## Layout

- `docs/RESOURCES.md`: the resources checked before they went into the catalog (URL, size, checksum, format,
  licence, terms for automated clients), and those left out, with the reason. Update it with any change to
  the catalog.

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
- Endpoints that change state use PUT, PATCH or DELETE, never GET or POST: the server grants no CORS
  preflight, so another site cannot send them. Keep the Host check against DNS rebinding.
- Tests never use the network. The downloader is tested against a local `http.server` serving small fixtures
  written for the tests, never excerpts of the real resources.

## Check a change

- `python3 -m unittest discover -s tests`.
- On each changed JS file, `node --input-type=module --check < file.js` (without the `<`, `node --check`
  misses the errors of an ES module).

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
