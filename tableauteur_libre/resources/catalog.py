"""The resources the app can install: what each is, where it comes from, its licence and what it costs.

Every resource here was checked before it went in: docs/RESOURCES.md says how (URL, size, checksum, format,
licence, terms for automated clients). Change both together. The texts are shown in the page, in French.

A file with a checksum is a fixed version: its size and checksum are checked after the download. A file
without one changes upstream (a weekly extract): its size is only an estimate, and the download is checked
against the size the server announces.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple
from urllib.parse import unquote, urlsplit

MB = 1000 ** 2
GB = 1000 ** 3


@dataclass(frozen=True)
class File:
    url: str
    size: int  # bytes: exact for a fixed version, else an estimate
    sha256: Optional[str] = None
    md5: Optional[str] = None
    fallback: Optional["File"] = None  # another official address, tried if this one fails

    @property
    def pinned(self):
        return bool(self.sha256 or self.md5)

    @property
    def name(self):
        """The name it is saved under: the last part of its URL."""
        return unquote(urlsplit(self.url).path.rsplit("/", 1)[-1])


@dataclass(frozen=True)
class Licence:
    name: str  # as shown: "CC BY-SA 4.0"
    spdx: str  # its SPDX id: "" for none (the public domain), LicenseRef-… for one SPDX does not list
    url: str  # its text: the page shows the name alone, with this link


@dataclass(frozen=True)
class Choice:
    value: str
    label: str
    # What this choice changes in the estimates (None: the resource's own). `items`: how many books, so that
    # a maximum number of them scales the estimates.
    download: Optional[int] = None
    built: Optional[int] = None
    items: int = 0


@dataclass(frozen=True)
class Option:
    name: str
    label: str
    default: object
    choices: Tuple[Choice, ...] = ()  # empty for a number
    minimum: int = 0  # for a number
    unit: str = ""  # for a number: the word after its field ("livres")
    unlimited: str = ""  # for a number whose 0 means no limit: the field is then empty, with this as placeholder

    def check(self, raw):
        """The value from the page's text, or None if it is not one this option takes."""
        if self.choices:
            return raw if any(c.value == raw for c in self.choices) else None
        try:
            value = int(raw)
        except (TypeError, ValueError):
            return None
        return value if value >= self.minimum else None


@dataclass(frozen=True)
class Resource:
    id: str
    name: str
    description: str  # what the resource is, as the page shows it: not how Tableauteur Libre uses or builds it
    panels: Tuple[str, ...]  # keys of PANELS
    homepage: str
    licence: Licence
    attribution: str  # who to credit, as Crédits shows it
    files: Tuple[File, ...]
    built: int  # bytes of the built database, an estimate
    # Rough time to install it on a recent computer, and on a Raspberry Pi 4: the first weighs it in the overall
    # progress bar (jobs.py). Never shown: the bars say how far an installation is.
    minutes: Tuple[int, int]
    version: str = ""  # "" when the date of the file is its version
    depends: Tuple[str, ...] = ("lexique",)
    recommended: bool = False  # ticked by "Installer les ressources": at most one per category (its first panel)
    options: Tuple[Option, ...] = ()
    changes: str = ""  # what Tableauteur Libre changed, as CC BY-SA asks to say
    cite: str = ""  # the work the authors ask to cite, if any
    interval: float = 0  # seconds between two requests to the same site, as its rules ask
    streamed: bool = False  # its files are read and deleted one at a time: they are never all on disk at once
    extra_download: int = 0  # bytes the builder downloads besides `files` (the books of Gutenberg)
    # What its builder writes, raised when the lookups need something an older database lacks: such a database is
    # offered an update (jobs.py, `outdated`).
    format: int = 1

    @property
    def download(self):
        return sum(f.size for f in self.files) + self.extra_download

    def option(self, name):
        return next((o for o in self.options if o.name == name), None)

    def defaults(self):
        return {o.name: o.default for o in self.options}

    def estimate(self, options=None, keep_downloads=False):
        """{download, built, disk}: what installing it with `options` costs. `disk`: the most it takes at once
        while it is built, the old version of an update not included."""
        opts = {**self.defaults(), **(options or {})}
        download, built, scale = self.download, self.built, 1.0
        for option in self.options:
            choice = next((c for c in option.choices if c.value == opts.get(option.name)), None)
            if choice:
                download = choice.download if choice.download is not None else download
                built = choice.built if choice.built is not None else built
                limit = opts.get("max_books") or 0
                if choice.items and limit and limit < choice.items:
                    scale = limit / choice.items
        fixed = sum(f.size for f in self.files)  # the catalog of Gutenberg: not scaled by the number of books
        download = int(fixed + (download - fixed) * scale)
        built = int(built * scale)
        if self.streamed and not keep_downloads:
            disk = max(f.size for f in self.files) + built
        else:
            disk = download + built
        return {"download": download, "built": built, "disk": disk}


# Where each resource is used: the groups of the Ressources window, in this order.
PANELS = {
    "base": "Base",
    "def": "Définition",
    "around": "Autour du mot",
    "syn": "Synonymes",
    "conj": "Conjugaison",
    "ex": "Exemples",
    "usage": "Usage",
}

CC_BY_SA_4 = Licence(
    "CC BY-SA 4.0", "CC-BY-SA-4.0", "https://creativecommons.org/licenses/by-sa/4.0/deed.fr")

NGRAM_BASE = "https://storage.googleapis.com/books/ngrams/books/20200217/fre/"


def _ngram(name, size, md5):
    return File(NGRAM_BASE + name, size, md5=md5)


CATALOG: Tuple[Resource, ...] = (
    Resource(
        id="lexique",
        name="Lexique 3.83",
        description=(
            "Une base de données lexicales du français : les formes des mots, leur lemme (« prit » → "
            "« prendre »), leur nature et leur fréquence dans les livres."),
        panels=("base",),
        homepage="http://www.lexique.org/",
        licence=CC_BY_SA_4,
        attribution="Boris New, Christophe Pallier et les contributeurs de Lexique",
        cite=("New, B., Pallier, C., Brysbaert, M. et Ferrand, L. (2004). Lexique 2 : A New French Lexical "
              "Database. Behavior Research Methods, Instruments, & Computers, 36(3), 516-524."),
        files=(File("https://www.lexique.org/databases/Lexique383/Lexique383.tsv", 25_850_780,
                    sha256="637ba37a767a66679c48371d673ece50cbf541b49a4e40e598963d4f3fbce52b"),),
        version="3.83",
        built=41 * MB,
        minutes=(1, 4),
        depends=(),
        recommended=True,
        changes=("Converti en SQLite ; ajout de listes tirées des colonnes de Lexique (homonymes, adverbes en "
                 "« -ment ») et d'un index pour l'orthographe proche."),
    ),
    Resource(
        id="wiktionnaire",
        name="Wiktionnaire",
        description=(
            "Le dictionnaire libre et collaboratif : définitions et exemples, étymologie, synonymes et antonymes, "
            "dérivés et apparentés, prononciation."),
        panels=("def", "around", "syn", "ex"),
        homepage="https://fr.wiktionary.org/",
        licence=Licence(
            "CC BY-SA 4.0 ou GFDL", "CC-BY-SA-4.0", "https://creativecommons.org/licenses/by-sa/4.0/deed.fr"),
        attribution="Les contributeurs du Wiktionnaire ; extraction par wiktextract (Tatu Ylonen), kaikki.org",
        cite=("Ylonen, T. (2022). Wiktextract: Wiktionary as Machine-Readable Structured Data. "
              "Proceedings of LREC 2022, 1317-1325."),
        files=(File("https://kaikki.org/dictionary/downloads/fr/fr-extract.jsonl.gz", 736_596_796),),
        built=750 * MB,
        minutes=(15, 90),
        recommended=True,
        changes=("Entrées en français seulement ; traductions, catégories, enregistrements audio, anagrammes et "
                 "tableaux de conjugaison retirés ; formes fléchies réduites à une ligne (« Pluriel de maison ») ; "
                 "citations indexées (SQLite FTS5), sauf celles tirées d'une traduction ; converti en SQLite."),
        format=3,
    ),
    Resource(
        id="thesaurus",
        name="Dictionnaire des synonymes",
        description=(
            "Le thésaurus du projet Dicollecte, celui de LibreOffice et de Grammalecte : environ 36 000 mots "
            "avec leurs synonymes."),
        panels=("syn",),
        homepage="https://grammalecte.net/",
        licence=Licence(
            "LGPL 2.1 ou ultérieure", "LGPL-2.1-or-later", "https://www.gnu.org/licenses/old-licenses/lgpl-2.1.html"),
        attribution="Frédéric Labbé, Laurent Godard (Indesko) et le projet Dicollecte",
        files=(File(
            "https://www.grammalecte.net/oxt/lo-oo-ressources-linguistiques-fr-v7.7.oxt", 3_016_834,
            sha256="9f679889ff60f787a06e74f271ed1b40d2fa0ee8cdd10ecbe56134cba9c71b05",
            fallback=File(
                "https://raw.githubusercontent.com/LibreOffice/dictionaries/fe691977c619/fr_FR/dictionaries/thes_fr.dat",
                4_801_627, sha256="52efa736c37f98d7f0abfe5dd4345b6f712880ca0ca664c15a8168d9475a0b46")),),
        version="2.3 (Grammalecte 7.7)",
        built=8 * MB,
        minutes=(1, 2),
        recommended=True,
        changes=("Converti en SQLite : chaque mot avec ses synonymes ; verbes pronominaux réécrits "
                 "(« plier(se) » devient « se plier »)."),
    ),
    Resource(
        id="wolf",
        name="WOLF",
        description=(
            "Le WordNet libre du français, construit automatiquement : les mots regroupés par sens."),
        panels=("syn",),
        homepage="https://github.com/omwn/omw-data",
        licence=Licence(
            "CeCILL-C", "CECILL-C", "https://cecill.info/licences/Licence_CeCILL-C_V1-fr.html"),
        attribution="Benoît Sagot et Darja Fišer (WOLF), dans l'Open Multilingual Wordnet 2.0",
        cite=("Sagot, B. et Fišer, D. (2008). Building a free French wordnet from multilingual resources. "
              "OntoLex 2008, Marrakech."),
        files=(File("https://raw.githubusercontent.com/omwn/omw-data/v2.0/wns/fra/wn-data-fra.tab", 3_268_432,
                    sha256="6effab15723bbb482f2922d42eb1db37c8586984ce7735ebfe0a096000b69f86"),),
        version="OMW 2.0",
        built=9 * MB,
        minutes=(1, 2),
        changes="Converti en SQLite par Tableauteur Libre, à la date de construction ci-dessus : lemmes regroupés par sens.",
    ),
    Resource(
        id="verbiste",
        name="Verbiste 0.1.49",
        description=(
            "Les modèles de conjugaison de plus de 7 000 verbes français, aux temps simples."),
        panels=("conj",),
        homepage="http://sarrazip.com/dev/verbiste.html",
        licence=Licence(
            "GPL 2 ou ultérieure", "GPL-2.0-or-later", "https://www.gnu.org/licenses/old-licenses/gpl-2.0.html"),
        attribution="Pierre Sarrazin",
        files=(File(
            "https://deb.debian.org/debian/pool/main/v/verbiste/verbiste_0.1.49.orig.tar.gz", 807_311,
            sha256="4a756133c0eba27b1a8e236dae53ae17325605ba486fe6cb2eb2be9966683fa5",
            fallback=File("http://sarrazip.com/dev/verbiste-0.1.49.tar.gz", 807_311,
                          sha256="4a756133c0eba27b1a8e236dae53ae17325605ba486fe6cb2eb2be9966683fa5")),),
        version="0.1.49",
        built=1 * MB,
        minutes=(1, 2),
        recommended=True,
        changes=("Liste des verbes et modèles de conjugaison convertis en SQLite ; temps composés, voix passive "
                 "et formes pronominales construits par Tableauteur Libre."),
    ),
    Resource(
        id="gutenberg",
        name="Project Gutenberg",
        description=(
            "Des livres en français du domaine public, dont tous les auteurs sont morts depuis plus de 70 ans."),
        panels=("ex", "around"),
        homepage="https://www.gutenberg.org/",
        licence=Licence(
            "Domaine public", "", "https://www.gutenberg.org/policy/permission.html"),
        attribution="Project Gutenberg et ses bénévoles",
        files=(File("https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv", 21_300_000),),
        extra_download=350 * MB,
        built=int(1.2 * GB),
        minutes=(60, 90),
        recommended=True,
        interval=2,
        options=(
            Option("set", "Genres", "romans", (
                Choice("romans", "Romans et nouvelles", items=1474),
                Choice("tous", "Tous : romans, théâtre, poésie, histoire, essais…",
                       download=21_300_000 + 750 * MB, built=int(2.7 * GB), items=3184),
            )),
            Option("max_books", "Limiter à", 0, unit="livres", unlimited="aucune limite"),
        ),
        changes=("En-tête et licence du Project Gutenberg retirés ; textes découpés en phrases et indexés "
                 "(SQLite FTS5) ; fréquence des mots calculée."),
    ),
    Resource(
        id="tatoeba",
        name="Tatoeba",
        description=(
            "Une base collaborative de phrases d'exemple : celles écrites directement en français par des membres "
            "dont c'est la langue maternelle."),
        panels=("ex",),
        homepage="https://tatoeba.org/fr",
        licence=Licence(
            "CC BY 2.0 FR", "LicenseRef-CC-BY-2.0-FR", "https://creativecommons.org/licenses/by/2.0/fr/deed.fr"),
        attribution="Les membres de Tatoeba",
        files=(
            File("https://downloads.tatoeba.org/exports/per_language/fra/fra_sentences_detailed.tsv.bz2", 14_975_488),
            File("https://downloads.tatoeba.org/exports/user_languages.tar.bz2", 844_138),
            File("https://downloads.tatoeba.org/exports/per_language/fra/fra_sentences_base.tsv.bz2", 3_948_726),
        ),
        built=16 * MB,
        minutes=(1, 5),
        interval=1,
        changes=("Phrases en français des membres de langue maternelle française seulement, sans celles traduites "
                 "d'une autre phrase ; indexées (SQLite FTS5)."),
        format=2,
    ),
    Resource(
        id="ngram",
        name="Google Books Ngram",
        description=(
            "La fréquence de chaque mot dans les livres numérisés par Google, année par année, de 1800 à 2019."),
        panels=("usage",),
        homepage="https://books.google.com/ngrams/",
        licence=Licence(
            "CC BY 3.0", "CC-BY-3.0", "https://creativecommons.org/licenses/by/3.0/deed.fr"),
        attribution="Google Books Ngram Viewer, version 3 (2020)",
        cite=("Michel, J.-B. et al. (2011). Quantitative Analysis of Culture Using Millions of Digitized Books. "
              "Science, 331(6014), 176-182."),
        files=(
            _ngram("totalcounts-1", 13_406, "3d09d82fa3b38c2e9ebecdd1efce112d"),
            _ngram("1-00000-of-00006.gz", 535_827_893, "690e3d6068dd255e5b3523e4b9a19415"),
            _ngram("1-00001-of-00006.gz", 865_432_045, "28282df0afaa2e64595af7991638fa7b"),
            _ngram("1-00002-of-00006.gz", 844_074_632, "feeb914ae8b1e74b32d45893207b3f42"),
            _ngram("1-00003-of-00006.gz", 878_235_945, "ba78b05a65b24d987670820ebe17788b"),
            _ngram("1-00004-of-00006.gz", 965_153_546, "d9dc86cc80bd7a5281ba7ff17ad9d157"),
            _ngram("1-00005-of-00006.gz", 1_175_184_377, "529b0479f978576324a37451ff2ca890"),
        ),
        version="20200217",
        built=63 * MB,
        minutes=(20, 300),
        streamed=True,
        changes=("Formes de Lexique seulement, majuscules confondues, entrées étiquetées (_NOUN…) écartées, "
                 "années 1800 à 2019 ; converti en SQLite."),
    ),
)

BY_ID = {r.id: r for r in CATALOG}
