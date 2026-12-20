# Tableauteur Libre

[![Tests and image](https://github.com/AnkhSquirrel/tableauteur-libre/actions/workflows/image.yml/badge.svg)](https://github.com/AnkhSquirrel/tableauteur-libre/actions/workflows/image.yml)
[![Licence: AGPL-3.0-or-later](https://img.shields.io/badge/licence-AGPL--3.0--or--later-blue)](LICENSE)

**A French word from every angle at once, on your own machine, from open data.**

Type a word, and one page shows its definition, synonyms, conjugation, examples from novels, the words found near
it, and its use over two centuries. There is also writing advice: vague words, paronyms, criticised uses, the
uses of each tense. Each source is openly licensed data that you download from inside the app. After that, a
search never leaves your machine.

> **En français.** Tableauteur Libre est une page web locale pour qui écrit en français : définition, synonymes,
> conjugaison, exemples tirés de romans, mots associés, évolution de l'usage et conseils d'écriture, tout sur une
> seule page. Les données (Wiktionnaire, Lexique, Verbiste, Project Gutenberg…) sont libres. Vous les téléchargez
> depuis l'application, et ensuite aucune recherche ne quitte votre ordinateur. Pour commencer :
> `python3 server.py` (Python 3.8 ou plus), ou Docker (voir plus bas). L'interface est en français.

## Features

| Panel | Source | What it shows |
|---|---|---|
| **Définition** | Wiktionnaire | Senses, labels, examples with their reference. A conjugated form leads to its verb (`prit` → `prendre`), and a misspelling to close spellings. |
| **Synonymes** | a thesaurus, the Wiktionnaire, WOLF | The closest synonyms first, then grouped by meaning, then antonyms. |
| **Conjugaison** | Verbiste | Every tense, the compound tenses, passive and pronominal forms (`je me suis levé`). |
| **Exemples** | Project Gutenberg, the Wiktionnaire, Tatoeba | Sentences from public-domain French books that hold the word, or the tense chosen in Conjugaison; the Wiktionnaire's quotations, those of the last 70 years first; Tatoeba's sentences, each with its author. Texts first written in French only: no translation. |
| **Autour du mot** | Gutenberg, Wiktionnaire | The words most often found near it, derived and related words, its etymology. |
| **Usage** | Google Books Ngram | The word against its closest synonyms, 1800–2019. |
| **Conseils** | written for this project | Lines above Définition (vague words such as *faire*, paronyms, criticised uses, participles, adverbs in *-ment*) with ways to rewrite, the uses of each tense, and a searchable répertoire. |

You also get a shared search history, themes, suggestions as you type, and a choice of sources for each panel.

**Why?** Online references show one angle per page, need a connection, and see every word you look up. Here
every angle is on the same screen, nothing is sent anywhere, and every piece of data comes with its licence and
credit.

## Quick start

**Requirements**:
- Python 3.8 or later, and nothing else, or Docker.
- Any OS: Linux (tested in CI), macOS, Windows, or an ARM board.
- Disk space for the data: the recommended set is about 1.1 GB to download and 1.9 GB on disk.

### With Python

```sh
git clone https://github.com/AnkhSquirrel/tableauteur-libre
cd tableauteur-libre
python3 server.py            # on Windows: py server.py
```

Without git, download the source zip of the [latest release](https://github.com/AnkhSquirrel/tableauteur-libre/releases/latest).

### With Docker

```sh
docker run -d --name tableauteur-libre -p 8000:8000 -v tableauteur-libre:/data \
  ghcr.io/ankhsquirrel/tableauteur-libre
```

For a server, a NAS or a single-board computer (Compose, updates, reverse proxy, systemd), see
[docs/SELF-HOSTING.md](docs/SELF-HOSTING.md).

### First run

Open `http://127.0.0.1:8000/`. With nothing installed yet, the home page offers **Installer les ressources**, with
the recommended set already ticked. The app works as soon as Lexique is installed, and each panel turns on when
its resource is ready. The installs run in the background, so the page can be closed meanwhile. Most of the time
goes to Project Gutenberg, which takes about an hour because the app waits 2 seconds between two books.

## Resources

| Resource | Panels | Licence | Download | On disk | Recommended |
|---|---|---|---|---|---|
| [Lexique 3.83](http://www.lexique.org/) | all: forms, lemmas, frequencies | CC BY-SA 4.0 | 26 MB | 41 MB | required |
| [Wiktionnaire](https://fr.wiktionary.org/), as extracted by [wiktextract](https://kaikki.org/) | Définition, Synonymes, Autour du mot, Exemples | CC BY-SA 4.0 or GFDL | 737 MB | 750 MB | yes |
| [Dictionnaire des synonymes](https://grammalecte.net/) (Dicollecte, Grammalecte 7.7) | Synonymes | LGPL-2.1-or-later | 3 MB | 8 MB | yes |
| [WOLF](https://github.com/omwn/omw-data), in the Open Multilingual Wordnet 2.0 | Synonymes | CeCILL-C | 3 MB | 8 MB | no |
| [Verbiste 0.1.49](http://sarrazip.com/dev/verbiste.html) | Conjugaison | GPL-2.0-or-later | 0.8 MB | 0.5 MB | yes |
| [Project Gutenberg](https://www.gutenberg.org/), French books | Exemples, Autour du mot | public domain | 0.37 GB (novels, about 1,500 books) or 0.77 GB (all, about 3,200) | 1.1 or 2.4 GB | yes (novels) |
| [Tatoeba](https://tatoeba.org/fr), sentences first written in French by native speakers | Exemples | CC BY 2.0 FR | 20 MB | 16 MB | no |
| [Google Books Ngram](https://storage.googleapis.com/books/ngrams/books/datasetsv3.html) (2020), French 1-grams | Usage | CC BY 3.0 | 5.3 GB | 63 MB | no |

Each resource is downloaded only when you ask, from its official distribution point (a dump, a release file, a
mirror), never by reading web pages. Downloads resume after an interruption and are checked (size, and checksum
for versioned files). Each resource becomes one SQLite database. [docs/RESOURCES.md](docs/RESOURCES.md) records
how each source and its licence were checked, and which sources were left out and why.

**Books.** Only books whose authors all died at least 71 years ago (in 2026: in 1955 or earlier) are used, or at
least 101 years ago for the authors "morts pour la France", whose works are protected 30 years longer in France. A
book whose authors' death years are unknown is left out, as are translations, dictionaries and erotic literature.

**Translations.** Exemples shows texts first written in French. The Wiktionnaire's quotations whose reference names
a translation ("traduit de l'anglais par…") are left out of it (Définition keeps them), and so are Tatoeba's
sentences translated from another, as Tatoeba records it.

## Privacy: offline by default

A search reads the local databases only, and the page loads nothing from elsewhere: its Content-Security-Policy
allows its own server only. The server goes online only for a download or an update check that you start in the
resource manager. The ↗ links open a source's own page, when you click them.

## Settings

| Option | Environment variable | Default |
|---|---|---|
| `--host` | `TABLEAUTEUR_LIBRE_HOST` | `127.0.0.1`; `0.0.0.0` to be reachable from other machines |
| `--port` | `TABLEAUTEUR_LIBRE_PORT` | `8000`, or the next free port |
| `--allowed-hosts` | `TABLEAUTEUR_LIBRE_ALLOWED_HOSTS` | the local names; add the names or addresses other machines use, separated by commas |
| `--data` | `TABLEAUTEUR_LIBRE_DATA` | `~/.local/share/tableauteur-libre` (Linux), `%LOCALAPPDATA%\tableauteur-libre` (Windows), `~/Library/Application Support/tableauteur-libre` (macOS) |
| `--no-browser` | | opens the browser |

The data folder holds the resources, the history, the search counts and the choices made in the page.

## Troubleshooting

- **"Hôte refusé"**: the name typed in the browser is not in `TABLEAUTEUR_LIBRE_ALLOWED_HOSTS`. Add it, without the
  port.
- **Port already in use**: the server tries the next nine ports and prints the address it uses. Choose one with
  `--port`.
- **A download stopped** (network, restart): Paramètres → Ressources → *Reprendre* (or *Réessayer* after an
  error). The download resumes where it stopped.
- **Not enough space**: the install window checks the free space before it starts. Leave out Ngram (5.3 GB to
  download) or choose the novels only for Gutenberg.

## Scope

Tableauteur Libre is French-only, runs on your own machine, and uses openly licensed data only. It is not a public
multi-user service: the page has no accounts, no password and no HTTPS (see
[docs/SELF-HOSTING.md](docs/SELF-HOSTING.md#before-you-start-security-model)).

## Documentation

- [docs/SELF-HOSTING.md](docs/SELF-HOSTING.md): Docker, Compose, image tags, reverse proxy, small boards.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): how the server, the resources and the page fit together.
- [docs/RESOURCES.md](docs/RESOURCES.md): every resource, its licence, and those left out.
- [docs/ADVICE.md](docs/ADVICE.md): the writing advice, its rules and sources.
- [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## Licence and credits

The code is under the GNU Affero General Public License, version 3 or later ([LICENSE](LICENSE)). If you run a
modified version for others over a network, offer them its source. The Crédits window links to it.

The repository and the image contain no third-party data: each instance downloads and builds its own copy, and
each resource keeps its own licence. Each panel names its source and licence in its footer, and Paramètres →
Crédits lists every installed resource: authors, licence, version or date, and the changes made. If you share
data the app has built (a data folder, an image with data), follow those licences in full: credit, licence text,
share-alike, and the source of GPL data.

The advice quotes Antoine Albalat's *L'Art d'écrire enseigné en vingt leçons* (1899) and *Le Travail du style*
(1904), with Flaubert's corrections, both in the public domain.
