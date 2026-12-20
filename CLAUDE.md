# CLAUDE.md

Tableauteur Libre is a local web page for writers of French that shows a word from several angles at once
(definition, words found near it, synonyms, conjugation, examples from novels, usage over time). Every source
is data under a free licence that the user downloads from inside the app, and everything runs on the user's
own machine.

## Run

```sh
python3 server.py              # opens http://127.0.0.1:8000
python3 -m tableauteur_libre --no-browser --data /tmp/tl-data
python3 -m unittest discover -s tests
docker build -t tableauteur-libre .   # the image: code only, data in the /data volume
docker compose up -d                  # compose.yaml, settings in .env (TABLEAUTEUR_LIBRE_IMAGE=tableauteur-libre)
```

Settings (`--host`, `--port`, `--allowed-hosts`, `--data`, or `TABLEAUTEUR_LIBRE_*`) are documented in
`tableauteur_libre/app.py` and the README. Python changes need a server restart; files in `web/` are read on every
request (`Cache-Control: no-store`), so a browser reload is enough.

## Layout

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) describes the server, the resource pipeline, the lookups, the page
and the tests. Keep it in step with the code. Beyond it:

- `README.md` is for users: features, quick start, resources with licences and sizes, settings, troubleshooting.
  Update it with the catalog, the settings or the panels.
- `docs/SELF-HOSTING.md`: Docker, Compose, image tags, systemd, reverse proxy, small boards.
- `docs/RESOURCES.md`: each resource as checked (URL, size, checksum, format, licence, terms for automated
  clients), and those left out with the reason. Update it with any change to `resources/catalog.py`.
- `docs/ADVICE.md`: the rules and public-domain sources of the advice texts (`web/js/poor.js`, `rewrites.js`,
  `confusions.js`, `tenses.js`).
- `CONTRIBUTING.md`: scope, conventions, the manual checks, the release steps. `SECURITY.md`: the threat model.
- `web/js/sources/README.md`: the contract of a panel's source.
- Mirrors to keep in step: `tableauteur_libre/text.py` and `web/js/util/text.js`; `HISTORY_MAX` (`config.py`) and
  `MAX` (`web/js/history.js`).
- `Dockerfile`: its last stage has no `RUN`, so the ARM images build without emulation. `/data` comes from a stage
  run on the build platform. It stops on SIGINT, and its health check asks the page on 127.0.0.1.
- `compose.yaml` takes its settings from a git-ignored `.env` and `compose.override.yaml`, so the file can be
  replaced as it is. It is hardened: read-only root, `/tmp` in memory, no capabilities, `no-new-privileges`,
  capped logs.
- `.github/workflows/image.yml` runs:
  - the tests on Python 3.8 and 3.14, the syntax of each JS module, and ruff;
  - then the image for amd64, arm64 and arm/v7: `main` on a push to main; `x.y.z`, `x.y` and `latest` on a `v*`
    tag; `sha-…` always;
  - on a tag, a GitHub Release with generated notes.

## Constraints

- **Authorised sources only.** A resource is used only if its licence allows downloading and using it
  locally. It is fetched from its official distribution point (a dump, a release file, a documented download
  endpoint), following the site's rules for automated clients (rate, a User-Agent naming the app and its
  repository). Never scrape an HTML page. If a licence or the terms of use are unclear, leave the resource out
  and ask. Ask the maintainer before any choice with legal consequences.
- Nothing may come from proprietary dictionaries, grammars or conjugation sites: no text, CSS, word list or
  example.
- **The repository ships no third-party data.** Each instance downloads and builds its own copy. If an image or
  release ever bundles data, follow that data's licence in full (credit, licence text, share-alike, the source
  of GPL data).
- **Offline by default.** The server goes on the network only when the user starts a download or an update
  check in the resource manager. A search never leaves the machine; the page loads nothing from outside (CSP
  `default-src 'self'`). A ↗ link to a source's own page, clicked by the user, is the only way out.
- **Credit everywhere.** Each panel names its source and licence in its footer; "Crédits" lists every
  installed resource (authors, licence with a link, version or date, changes made).
- **Books in the public domain in France**: all authors died in or before the current year minus 71, or minus
  101 for the authors "morts pour la France" (`MORTS_POUR_LA_FRANCE` in `build_gutenberg.py`: their 30 extra years
  are counted on top of the 70). The ordinary wartime extensions fall within the 70 years (Cour de cassation,
  2007). A book whose authors' death years are unknown is left out.
- Code licence: AGPL-3.0-or-later.
- Python 3.8+, standard library only. Vanilla JavaScript ES modules, no build step, no dependencies,
  relative URLs (the page works behind a reverse proxy at a sub-path). Ruff runs in CI only.
- No browser automation in the repository, the image or CI (no Playwright, Puppeteer, Selenium).
- UI text in French; code, comments and docs in English. Comments explain why, not what. The name is
  **Tableauteur Libre** everywhere: UI, logs, docs, package `tableauteur_libre`, env vars `TABLEAUTEUR_LIBRE_*`,
  folder `tableauteur-libre`.
- No fixed colour in the page's own elements: only the CSS variables of `base.css`, so every theme works.
- One typeface for the whole page, `--font` in `base.css`: no other `font-family`, quotations included.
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
- `ruff check .` when ruff is at hand (CI runs it).
- The manual checks in `CONTRIBUTING.md` that the change touches: the page on an empty `--data` folder, the
  searches per resource, and Docker after a change to the Dockerfile, `.dockerignore`, `compose.yaml` or what the
  server reads or writes.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/), committed straight on `main`:

```
type(scope): short imperative summary

Optional body explaining why.
```

- Types: `feat`, `fix`, `refactor`, `docs`, `style`, `test`, `chore`, `perf`, `build`, `ci`.
- Scopes: `server`, `web`, `resources`, `chart`, `docs`.
- Update `docs/ARCHITECTURE.md` (and this file) with each commit that changes the layout, a constraint or a check.
- Releases: see `CONTRIBUTING.md`.
