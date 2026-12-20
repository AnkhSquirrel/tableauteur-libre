# Contributing

Bug reports, fixes and proposals for new openly licensed resources are welcome. Before a large change, open an
issue that describes it.

## Scope

Tableauteur Libre:
- is **French-only**: the interface and the data;
- **runs on the user's machine** and stays offline unless the user starts a download;
- uses **openly licensed data only**, downloaded from each source's official distribution point (a dump, a
  release file, a documented endpoint). It **never scrapes** web pages;
- ships **no third-party data**: each instance downloads and builds its own copy;
- is **not a public multi-user service** (no accounts, no authentication).

Proposals outside this scope do not fit the project.

## Development

No dependencies, no build step: Python 3.8+ (standard library only) and vanilla JavaScript ES modules.

```sh
python3 server.py --data /tmp/tl-data           # a throwaway data folder
python3 -m unittest discover -s tests           # never touches the network
node --input-type=module --check < web/js/app.js  # each changed JS module (stdin: an ES module)
ruff check .                                    # lint (ruff.toml), as in CI
```

Python changes need a server restart. Files in `web/` are read on every request, so a browser reload is enough.
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) describes how the code fits together.

### Conventions

- **Python**: 3.8-compatible, standard library only, lines up to 120 characters.
- **JavaScript**:
  - no dependencies, relative URLs only;
  - build the DOM with `web/js/util/ui.js`, never from HTML strings, because what a resource contains is text,
    not markup.
- **CSS**: colours only through the variables of `web/css/base.css`, so every theme works; one typeface,
  its `--font`, for every element.
- **Language**: UI text in French; code, comments and docs in English. Comments explain *why*, not *what*.
- **Tests**:
  - never use the network;
  - the downloader is tested against `tests/fileserver.py`;
  - builders are tested on small files written for the test, never on excerpts of the real data.
- **HTTP**: endpoints that change state use `PUT`, `PATCH` or `DELETE`, never `GET` or `POST` (see the design
  decisions in ARCHITECTURE.md).
- **Commits**: [Conventional Commits](https://www.conventionalcommits.org/).
  - Types: `feat`, `fix`, `refactor`, `docs`, `style`, `test`, `chore`, `perf`, `build`, `ci`.
  - Scopes: `server`, `web`, `resources`, `chart`, `docs`.
  - The release notes are generated from these messages.

## Proposing a resource

Open a *New resource* issue with:
- the official distribution point;
- the licence, with a link to its text;
- the site's terms for automated clients (rate limits, User-Agent).

A resource is added only if its licence allows downloading it and using it locally, and if it can be fetched
without reading HTML pages. [docs/RESOURCES.md](docs/RESOURCES.md) shows what is checked, and lists the sources
already left out.

## Manual checks

The page has no browser tests, by design. Before a release, run the server on an empty `--data` folder and check
the items below.

- **First run**:
  - the home page offers *Installer les ressources*, which opens the manager with the recommended set ticked;
  - *Tout décocher* leaves only Lexique, ticked and locked; *Tout cocher* ticks every resource;
  - each category shows what its ticked resources weigh;
  - every panel has its category: Exemples and Autour du mot name the Wiktionnaire on their line « Aussi », whose
    click unfolds Définition on it;
  - a search names Lexique in Définition.
- **Lexique**:
  - install it, cancel, resume; *Tout annuler* from the home card and from the window brings back the welcome
    card, with `downloads/` empty;
  - searches:
    - `prit` → `prendre`, a verb in the history; `suis` → `être`;
    - `fermée`, `chuchotant`, `lentement`;
    - `maisson`: close spellings, not counted; `coeur` → `cœur`;
  - suggestions for `sil`, `evan`, `coeur`.
- **Wiktionnaire**:
  - `maison`: senses, examples, ↗;
  - `maisons` → "Pluriel de maison";
  - `pomme de terre`, `se lever`, `été`;
  - Exemples: the header's button goes from Gutenberg to the quotations, those of the last 70 years first, each
    with its reference and ↗ to its entry; `prit` on the passé simple; *Plus d'exemples*; no reference with
    "traduit" or "traduction";
  - a database built by an older version (`format` lower than the catalog's): Ressources offers *Mettre à jour*,
    and Exemples skips its quotations.
- **Verbiste**:
  - Conjugaison opens on the passé simple;
  - `prendre`: in both voices, the tense stays;
  - `se lever` (`je me suis levé`), `s'enfuit` (`nous nous sommes enfuis`);
  - `aller` (être), `haïr`, `pleuvoir`;
  - `maison`, `été` and `pomme de terre` fold the panel.
- **Thesaurus**:
  - `maison`: bars, groups; a synonym searches its word, and Back returns;
  - `maisons` → `maison` in the header;
  - `triste`;
  - the header's button switches to the Wiktionnaire (antonyms), then to WOLF.
- **Gutenberg** (a few books: *Limiter à … livres*):
  - `prit`: Exemples on the passé simple, then on the tense clicked in Conjugaison, in either voice;
  - `maison`: *Plus d'exemples*;
  - `coeur`: `cœur` and `coeur` both in bold;
  - `été` and `ete` give different results.
- **Tatoeba**:
  - `maison`: the header's button of Exemples reaches Tatoeba; each sentence with its member and ↗, its page on
    tatoeba.org showing it as an original, not a translation;
  - `prit` on the passé simple; *Plus d'exemples*; Crédits lists Tatoeba.
- **Autour du mot**:
  - `prendre` (parti, congé…), `cœur` (battre, palpiter…);
  - `maisons` with the Wiktionnaire: the dérivés and the etymology of `maison`.
- **Ngram** (5.3 GB):
  - Usage for `maison` against its synonyms;
  - the header's button of Synonymes changes them;
  - a click in the legend searches the synonym;
  - the tooltip; the themes.
- **Advice**:
  - `faire`: a vague verb, level 1: the bars, its bubble, "~" in the history and the home page's tile;
  - `choses`;
  - `chuchotant`: the participle line instead of the verbs line;
  - `étudiant`: the verbs line;
  - `lentement`;
  - `conjoncture` and `apporter`: paronyms;
  - `se rappeler` and `au final`: criticised uses;
  - the "?" on the tense chosen in Conjugaison, in either voice;
  - the répertoire: no tab open at first, tabs (a second click closes one), the filter (`conjoncture`), a word
    searched from it.
- **Everywhere**:
  - the themes, Stockage, Crédits, the history and its counts, a narrow window;
  - with no job running, the server opens no outgoing connection (`ss -tnp`).
- **After a change to the Dockerfile, `.dockerignore`, `compose.yaml` or the data the server reads or writes**:
  - `docker build -t tableauteur-libre .`;
  - in a scratch folder with a `.env` (`TABLEAUTEUR_LIBRE_IMAGE=tableauteur-libre`, another port), on an empty
    volume, run `docker compose -p another-name up -d`, then check:
    - the page loads, and another host name gets *Hôte refusé*;
    - the container is `healthy`;
    - Lexique installs under the read-only root;
    - `docker compose stop` takes under a second, and a download it stopped shows as interrupted;
  - `docker buildx build --platform linux/arm64,linux/arm/v7 .` succeeds.

## Every January

The public-domain rule moves one year, and Project Gutenberg receives the books that have just entered the US
public domain. Check the catalog's French authors who died in a war year (`pg_catalog.csv`, now 71 to 101 years
back) against `MORTS_POUR_LA_FRANCE` in `build_gutenberg.py`. Wikisource's `Aide:Auteurs_morts_pour_la_France`
lists them. Record the check in `docs/RESOURCES.md`.

## Releasing

1. Set `__version__` in `tableauteur_libre/__init__.py` (`x.y.z`), and commit it as `chore: release x.y.z`.
2. `git tag vx.y.z && git push origin main vx.y.z`.
3. CI checks that the tag matches `__version__`, builds the image (`x.y.z`, `x.y`, `latest`), and publishes a
   GitHub Release whose notes are generated from the commits.
