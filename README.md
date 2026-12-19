# Tableauteur Libre

A local web page for writers of French. Type a word, and see it from several angles at once: its definition,
the words found near it, its synonyms, its conjugation, examples from novels, and its use over two centuries.
Every source is data under a free licence that you download from inside the app, and everything runs on your own
machine: a search never leaves it.

The page is in French.

## What it shows

- **Définition**, from the Wiktionnaire: senses, labels, examples with their reference, and a link to the entry. A
  conjugated form leads to its verb (`prit` → `prendre`); an unknown word gets the close spellings (`maisson` →
  `maison`).
- **Synonymes**, from a thesaurus, the Wiktionnaire or WOLF: the closest first, ranked by the number of maximal
  cliques of the synonyms' graph that hold both words, then by meaning, then the antonyms.
- **Conjugaison**, from Verbiste: every tense, the compound tenses, the passive voice and the pronominal forms
  (`je me suis levé`), with shortcuts per tense.
- **Exemples**, from French books of Project Gutenberg: sentences holding the word, or the forms of the tense
  chosen in Conjugaison, two at most per book, with the author, the title and a link to the book.
- **Autour du mot**: the words most often found near it in those books, and its etymology, or the Wiktionnaire's
  derived and related words.
- **Usage**, from Google Books Ngram: the word against its closest synonyms, 1800-2019.
- **Advice**: a line above Définition for a word often taken for another, a criticised use, a present participle,
  an adverb in "-ment" or a vague word ("faire", "chose"), each with ways to rewrite the sentence; the uses of
  each tense; and the Répertoire de conseils (the book in the header), which lists them all.

A shared history and the number of searches of each word, themes, and suggestions as you type. Each panel's
sources can be reordered or switched off (Paramètres → Sources).

## Run it

Python 3.8 or later, and nothing else: the server uses the standard library only.

```sh
git clone https://github.com/AnkhSquirrel/tableauteur-libre
cd tableauteur-libre
python3 server.py
```

It opens `http://127.0.0.1:8000/`. With nothing installed, the home page offers one button, **Installer les
ressources**. It shows every resource under the panel it feeds first, one folding section per panel; a click on a
resource's name shows its description, licence and sizes; each section gives what its ticked resources weigh to
download. The recommended resources come ticked: about 1.1 GB to download and 1.7 GB on disk (most of the time
goes to the 2-second wait between two books from Project Gutenberg). Lexique, which every other resource needs, stays ticked. "Tout décocher" clears the other ticks to
choose others; "Tout cocher" ticks every resource; "Cocher les recommandées" ticks the recommended again.

"Installer la sélection…" then lists the resources chosen, by panel, with their licences and the sizes, and checks
the free space. One confirmation, then it runs alone; the page can be closed meanwhile. "Tout annuler" stops it
and deletes what it downloaded.

The window stays in the settings menu (Paramètres → Ressources). The app works as soon as Lexique is installed,
and each panel turns on when its resource is ready.

| Setting | Environment variable | Default |
|---|---|---|
| `--host` | `TABLEAUTEUR_LIBRE_HOST` | `127.0.0.1`; `0.0.0.0` to be reachable from other machines |
| `--port` | `TABLEAUTEUR_LIBRE_PORT` | `8000`, or the next free port |
| `--allowed-hosts` | `TABLEAUTEUR_LIBRE_ALLOWED_HOSTS` | the local names; add the names (or addresses) other machines use, separated by commas |
| `--data` | `TABLEAUTEUR_LIBRE_DATA` | `$XDG_DATA_HOME/tableauteur-libre` (`~/.local/share/…`), `%LOCALAPPDATA%\tableauteur-libre`, `~/Library/Application Support/tableauteur-libre` |
| `--no-browser` | | opens the browser |

The data folder holds the resources, the history, the counts and the choices made in the page.

On a network: `TABLEAUTEUR_LIBRE_HOST=0.0.0.0 TABLEAUTEUR_LIBRE_ALLOWED_HOSTS=raspberrypi.local python3 server.py`.
The server answers no other host name: a defence against DNS rebinding. Its address is meant for a home
network: it has no password and no HTTPS.

## Resources

| Resource | Panels | Licence | Download | On disk | Recommended |
|---|---|---|---|---|---|
| [Lexique 3.83](http://www.lexique.org/) | all: forms, lemmas, frequencies | CC BY-SA 4.0 | 26 MB | 41 MB | required |
| [Wiktionnaire](https://fr.wiktionary.org/), as extracted by [wiktextract](https://kaikki.org/) | Définition, Synonymes, Autour du mot | CC BY-SA 4.0 or GFDL | 737 MB | 530 MB | yes |
| [Dictionnaire des synonymes](https://grammalecte.net/) (Dicollecte, Grammalecte 7.7) | Synonymes | LGPL-2.1-or-later | 3 MB | 8 MB | yes |
| [WOLF](https://github.com/omwn/omw-data), in the Open Multilingual Wordnet 2.0 | Synonymes | CeCILL-C | 3 MB | 8 MB | no |
| [Verbiste 0.1.49](http://sarrazip.com/dev/verbiste.html) | Conjugaison | GPL-2.0-or-later | 0.8 MB | 0.5 MB | yes |
| [Project Gutenberg](https://www.gutenberg.org/), French books | Exemples, Autour du mot | public domain | 0.37 GB (novels, about 1,500 books) or 0.77 GB (all, about 3,200) | 1.1 or 2.4 GB | yes (novels) |
| [Google Books Ngram](https://storage.googleapis.com/books/ngrams/books/datasetsv3.html) (2020), French 1-grams | Usage | CC BY 3.0 | 5.3 GB | 63 MB | no |

Every resource needs Lexique. `docs/RESOURCES.md` records how each was checked (address, size, checksum, format,
licence, terms for automated clients), and the resources left out, with the reason.

How they are installed:
- Only when you ask, from each resource's official distribution point: a dump, a release file, a mirror. The app
  never reads a web page. It names itself and this repository in its User-Agent, and waits 2 seconds between two
  books from Project Gutenberg's mirror.
- One file at a time, in a background thread: a download resumes after an interruption or a restart, and is
  checked (size, and checksum when the file is versioned). It can be cancelled.
- Each resource becomes one SQLite database in the data folder. The build reads each download as a stream and
  writes in batches: it never holds a dump in memory. It replaces the previous database only once it succeeds;
  then the downloads are deleted, unless Paramètres → Stockage → "Garder les fichiers téléchargés" is ticked.
- Paramètres → Ressources: cancel, retry, resume, check for updates, update, delete; "Tout annuler" stops every
  installation and deletes what it downloaded (what is installed stays). Paramètres → Stockage: the space each
  resource takes, under its panel, and the files downloaded.

**Books.** Only books whose authors all died at least 71 years ago (in 2026: in 1955 or earlier) are used; a book
whose authors' death years are unknown is left out, as are translations, dictionaries and erotic literature (by
the catalog's subjects). This rule ignores France's wartime extensions: you remain responsible for your use of
the texts.

## Offline by default

A search reads the local databases only, and the page loads nothing from outside (its Content-Security-Policy
allows its own server only). The server goes on the network only for a download or an update check started in
the resource manager. The ↗ links open a source's own page, when you click them.

## Docker: a server, a NAS, a Raspberry Pi

An image for amd64, arm64 and arm/v7 (a PC; a Raspberry Pi with a 64-bit or a 32-bit system) is built from this
repository: `ghcr.io/ankhsquirrel/tableauteur-libre`, tagged `latest`, each version (`1.2.0`, `1.2`) and
`sha-<commit>`. It holds the code only; the data goes in the `/data` volume, and stays there across updates. The
server runs as user 1000.

### With Docker Compose

`compose.yaml` is all the machine needs. Put it in a folder, with a file `.env` beside it for the settings (each
line can be left out):

```sh
# The names or addresses typed in the browser, without the port, separated by commas. localhost always works.
TABLEAUTEUR_LIBRE_ALLOWED_HOSTS=raspberrypi.local,192.168.1.10
# The port on this machine (8000). 127.0.0.1:8000: reachable from this machine only, for a reverse proxy.
TABLEAUTEUR_LIBRE_PORT=8000
# Another image: a version, a commit (sha-<commit>), or one built here (tableauteur-libre).
TABLEAUTEUR_LIBRE_IMAGE=ghcr.io/ankhsquirrel/tableauteur-libre:latest
# Where the data goes: the volume `data`, or a folder of this machine, made beforehand and owned by user 1000.
#TABLEAUTEUR_LIBRE_VOLUME=/mnt/disk/tableauteur-libre
```

Then, in that folder:

```sh
docker compose up -d                          # start; it starts again with the machine
docker compose pull && docker compose up -d   # update
docker compose logs -f                        # what the server says
docker compose down                           # stop; the data stays
```

The page is at `http://raspberrypi.local:8000/` (the machine's name or address) from the other machines of the
network. Any name left out of `TABLEAUTEUR_LIBRE_ALLOWED_HOSTS` gets "Hôte refusé". The container's root is
read-only (only `/data` and `/tmp` can be written), it has no Linux capabilities, and its logs are capped at 3 MB.
It is on Docker's own network (`bridge`): Compose creates none for it. `docker compose ps` shows `healthy` once the
page answers.

### With Docker alone

```sh
docker run -d --name tableauteur-libre --restart unless-stopped -p 8000:8000 -v tableauteur-libre:/data \
  -e TABLEAUTEUR_LIBRE_ALLOWED_HOSTS=raspberrypi.local ghcr.io/ankhsquirrel/tableauteur-libre
```

To build the image yourself, on any of these machines: `docker build -t tableauteur-libre .`, then
`TABLEAUTEUR_LIBRE_IMAGE=tableauteur-libre` in `.env`.

### Behind a reverse proxy

The page uses relative addresses only: it works behind nginx, Caddy or Traefik, at the root of a name or under a
path. The proxy must pass the `Host` header, and that name must be in `TABLEAUTEUR_LIBRE_ALLOWED_HOSTS`. With nginx,
under `/tableauteur-libre/`:

```nginx
location /tableauteur-libre/ {
    proxy_pass http://127.0.0.1:8000/;
    proxy_set_header Host $host;
}
```

When the proxy runs in a container, put Tableauteur Libre on the proxy's Docker network (`proxy`, say) in a
`compose.override.yaml` beside `compose.yaml` (Compose reads both), and point the proxy to
`http://tableauteur-libre:8000`:

```yaml
services:
  tableauteur-libre:
    network_mode: proxy
```

Whoever reaches the page can install and delete resources and clear the history. Keep it on your own network, or
ask for a password at the proxy (nginx's `auth_basic`).

### On a Raspberry Pi

A Raspberry Pi with 1 GB of memory or more (the builds were written for 1 to 4 GB), Raspberry Pi OS (64-bit or
32-bit) and Docker. Give the data folder room: the recommended set takes 1.7 GB, and Ngram needs 1.2 GB more while
it reads its largest file. An SD card is slow to write: on a USB disk, the resources build faster
(`TABLEAUTEUR_LIBRE_VOLUME`).

## Licence and credits

The code is under the GNU Affero General Public License, version 3 or later (`LICENSE`). If you run a modified
version for others over a network, offer them its source; the Crédits window links to it.

The repository and the image contain no third-party data: each instance downloads and builds its own copy. Each
resource keeps its own licence. Each panel names its source and licence in its footer, and Paramètres → Crédits
lists every installed resource: authors, licence, version or date, and the changes made. If you share data the
app has built (a data folder, an image with data), follow those licences in full: credit, licence text,
share-alike, and the source of GPL data.

The advice quotes Antoine Albalat's *L'Art d'écrire enseigné en vingt leçons* (1899) and *Le Travail du style*
(1904), with Flaubert's corrections, both in the public domain; `docs/ADVICE.md` says how its texts were written.

## Development

```sh
python3 -m unittest discover -s tests                # never goes on the network
node --input-type=module --check < web/js/app.js     # each changed module
```

The tests of the downloader use a local server and small files written for them. Commits follow
[Conventional Commits](https://www.conventionalcommits.org/).
