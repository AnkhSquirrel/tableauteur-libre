# Resources

Tableauteur Libre ships no third-party data. Each instance downloads the resources below from their official
distribution points, when its user asks for them in the resource manager, and builds its own SQLite copy of
each (`<data>/resources/<id>.sqlite3`). This file records what was checked before any of them went into the
catalog (`tableauteur_libre/resources/catalog.py`), and why some were left out.

Checked on 2026-12-19 with HEAD requests and partial reads (nothing stored). Each licence text was read at its
source.

| id | Resource | Feeds | Licence | Download | Built | Recommended |
|---|---|---|---|---|---|---|
| `lexique` | Lexique 3.83 | base: suggestions, lemmas, homonyms, participles, adverbs, close spellings, corpus forms | CC BY-SA 4.0 | 25.9 MB | 41 MB | required |
| `wiktionnaire` | French Wiktionary through wiktextract (kaikki.org) | Définition, Autour du mot (dérivés, apparentés, étymologie), Synonymes, Exemples (quotations), auxiliaries | CC BY-SA 4.0 or GFDL (reuser's choice) | 736.6 MB | 0.75 GB | yes |
| `thesaurus` | Dictionnaire des synonymes myThes 2.3 (Dicollecte, Grammalecte package v7.7) | Synonymes | LGPL-2.1-or-later | 3.0 MB | 7.6 MB | yes |
| `wolf` | WOLF, as packaged by Open Multilingual Wordnet 2.0 | Synonymes | CeCILL-C | 3.3 MB | 8.2 MB | no (noisy) |
| `verbiste` | Verbiste 0.1.49 | Conjugaison | GPL-2.0-or-later | 0.8 MB | 0.5 MB | yes |
| `gutenberg` | Project Gutenberg, French books | Exemples, Mots associés | public domain in the US; filtered for France | catalog 21.3 MB, plus texts ~0.35 GB gzipped ("Romans", 1,474 books) or ~0.75 GB ("Tous", 3,184) | ~1.1 GB or ~2.4 GB (0.74 MB a book) | yes ("Romans") |
| `tatoeba` | Tatoeba, sentences first written in French by native speakers | Exemples | CC BY 2.0 FR | 19.8 MB | 16 MB | no |
| `ngram` | Google Books Ngram v3 (20200217), French 1-grams | Usage | CC BY 3.0 | 5.26 GB | 63 MB | no (opt-in) |

Every resource depends on `lexique`. The built sizes were measured on a full install on 2026-12-19 (Gutenberg: 28
books); the catalog's estimates, used to check the free space, round them up.

Decisions taken by the maintainer on 2026-12-19: Lexique 3.83 rather than 4.10; Littré left out (no official
distribution point); Ngram opt-in (not among the recommended resources); Wiktionnaire's quotations shown
as Wiktionnaire shows them, each with its reference and a link to the entry. On 2026-12-20: the authors "morts pour
la France" handled in Gutenberg's rule (100 years), and no warning in the page; the Wiktionnaire's quotations in
Exemples, those of the last 70 years first; Tatoeba in Exemples, native speakers only, not recommended: one
recommended resource per category (Gutenberg in Exemples); no translation in Exemples, always (no setting): the
Wiktionnaire's quotations whose reference names one are left out, and so are Tatoeba's sentences translated from
another.

## Lexique 3.83

- `https://www.lexique.org/databases/Lexique383/Lexique383.tsv`: 25,850,780 bytes, sha256
  `637ba37a767a66679c48371d673ece50cbf541b49a4e40e598963d4f3fbce52b`, Range supported, ETag.
- A UTF-8 TSV of 35 columns (`ortho phon lemme cgram genre nombre freqlemfilms2 freqlemlivres freqfilms2
  freqlivres infover …`) and 142,694 rows; `œ` is written `oe` (`coeur`).
- Licence: CC BY-SA 4.0, stated on lexique.org and in openlexicon's README. The site has no terms for
  automated clients.
- Credit: Boris New, Christophe Pallier and contributors.
- Not chosen: Lexique 4.10 (`https://www.lexique.org/databases/Lexique/Lexique410.zip`, 48.9 MB, 189,863
  forms, IPA, frequencies from film subtitles only, one row shifted: `feeder`). 3.83 has book frequencies,
  which order the suggestions and decide the participle and "-ment" rules.

## Wiktionnaire

- `https://kaikki.org/dictionary/downloads/fr/fr-extract.jsonl.gz`: 736,596,796 bytes, Last-Modified
  2026-10-30 (extracted from the 2026-10-01 frwiktionary dump, updated about weekly), so no fixed checksum:
  size from Content-Length, ETag for updates, Range supported.
- One JSON object per line; keep `lang_code == "fr"`. Fields seen: `word pos pos_title senses[glosses,
  examples{text, ref, bold_text_offsets}] sounds[ipa] etymology_texts forms[form, tags] synonyms antonyms
  derived related paronyms notes hypernyms …`. Compound forms (tags `multiword-construction`, `perfect`) show
  the auxiliary.
- Licence: kaikki.org/dictionary says "the same licenses as Wiktionary - both CC-BY-SA and GFDL". Wikimedia's
  Terms of Use §7 says CC BY-SA 4.0 and GFDL, "Reusers may comply with either", attribution by a link to the
  page. kaikki.org asks for a link (and, in research, a citation of Tatu Ylonen, *Wiktextract: Wiktionary as
  Machine-Readable Structured Data*, LREC 2022).
- Not chosen: the post-processed `kaikki.org-dictionary-Français.jsonl` (3.29 GB), deprecated by the
  maintainers (wiktextract issue #1178).
- Examples include short quotations of copyrighted works, which Wiktionnaire publishes under the right of
  quotation; they are kept, with their reference.
- Exemples searches the quotations (the examples with a reference), each shown with its reference and a link to
  its entry, as in Définition. Those whose reference names a translation ("traduit de l'anglais par…", "trad.",
  "traduction de…", "texte établi et traduit", "translated", "adapté de l'américain par…") are left out of it, so
  that Exemples shows texts first written in French; Définition keeps them. A reference that does not say it quotes
  a translation ("Homère, Odyssée") stays; a work about translation ("Quatre essais sur la traduction") goes with
  them, which costs a few quotations.
- Measured on 2026-12-20 (extract of 2026-10-30): 468,271 quotations once each (same words, whatever the
  punctuation), 422,025 with a year in their reference, 271,658 after 1955. 12,972 of them name a translation (7,741
  after 1955), which leaves 455,299. Built in 2 minutes on a desktop computer once downloaded; the database grows
  from 530 MB to about 0.75 GB.

## Thesaurus (myThes)

- `https://www.grammalecte.net/oxt/lo-oo-ressources-linguistiques-fr-v7.7.oxt`: 3,016,834 bytes, sha256
  `9f679889ff60f787a06e74f271ed1b40d2fa0ee8cdd10ecbe56134cba9c71b05`, a zip. Only
  `dictionaries/thes_fr.dat` (4,801,627 bytes) and `dictionaries/README_thes_fr.txt` are read.
- The same file is in LibreOffice's repository (commit fe691977c619,
  `https://raw.githubusercontent.com/LibreOffice/dictionaries/fe691977c619/fr_FR/dictionaries/thes_fr.dat`,
  sha256 `52efa736c37f98d7f0abfe5dd4345b6f712880ca0ca664c15a8168d9475a0b46`), the fallback.
- myThes format: `UTF-8`, then `word|n` followed by n lines `(Nom)|syn|syn…`. 36,241 entries, 98% of them
  with a single meaning line: the thesaurus alone cannot group synonyms by meaning.
- Licence (README): LGPL-2.1-or-later.
- Credit: Frédéric Labbé, Laurent Godard (Indesko), Dicollecte.

## WOLF

- `https://raw.githubusercontent.com/omwn/omw-data/v2.0/wns/fra/wn-data-fra.tab` (pinned to the v2.0 tag):
  3,268,432 bytes, sha256 `6effab15723bbb482f2922d42eb1db37c8586984ce7735ebfe0a096000b69f86`.
- Header `# WOLF (Wordnet Libre du Français) fra … CeCILL-C`, then `synset<TAB>fra:lemma<TAB>word`: 59,091
  synsets, 102,647 lemmas.
- Licence: CeCILL-C (LICENSE beside it). §5.1 allows any use. §5.2 asks that a modified copy name who changed
  it and when, which the `meta` table of the built database records.
- Credit: Benoît Sagot and Darja Fišer, *Building a free French wordnet from multilingual resources*, LREC
  2008.
- Its quality is low (`silence` → `relais`, `sur`), so it is off by default.

## Verbiste

- `https://deb.debian.org/debian/pool/main/v/verbiste/verbiste_0.1.49.orig.tar.gz`, else
  `http://sarrazip.com/dev/verbiste-0.1.49.tar.gz` (HTTPS refused; HTTP redirects to an OVH host). The two
  are byte-identical: 807,311 bytes, sha256
  `4a756133c0eba27b1a8e236dae53ae17325605ba486fe6cb2eb2be9966683fa5`.
- Read `data/verbs-fr.xml` (7,017 verbs, `<v><i>abaisser</i><t>aim:er</t></v>`, optional `<aspirate-h/>`)
  and `data/conjugation-fr.xml` (148 templates: infinitive, indicative present, imperfect, future and simple
  past, conditional, subjunctive present and imperfect, imperative, participles).
- Licence: the header of each file says GPL-2.0-or-later.
- Credit: Pierre Sarrazin.

## Project Gutenberg

- Catalog: `https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv`, 21.3 MB, rebuilt weekly. Columns
  `Text# Type Issued Title Language Authors Subjects LoCC Bookshelves`. Its data is "granted to the public
  domain", and it is meant for automated use (robot access policy).
- Selection: 4,207 French texts (catalog of 2026-11-08). Each person must have a death year ≤ current year −
  71 (`Name, 1802-1885`; roles in `[…]`).
  - Illustrators, engravers, composers and the like are ignored: they add no text to a `.txt`.
  - Any translator excludes the book: translations are out. So does a subject "Translations into …" (added
    while building: some translations name no translator).
  - Excluded by subject or bookshelf: erotic, dictionary, glossary, vocabulary, Bible or sacred texts.
  - Result: 3,184 books, of which 1,474 are "Romans" (bookshelves `Category: Novels`,
    `Category: Short Stories`, `FR Nouvelles`, or subjects with `fiction`, `short stories`, `novels`). With the
    catalog of 2026-12-19 and the subject rule above: 3,181 books, 1,496 "Romans".
  - 580 books are left out because a death year is unknown, or the person is alive. "Various", "Anonymous" and
    "active 16th century" give no death year, so they leave the book out too.
  - Not caught by these rules: 23 of the 59 books on the shelf `FR Séduction et libertinage`, some of them
    erotic, others not (*Les Liaisons dangereuses*). Left to the maintainer's decision.
  - Found while building: a few old files lost their accents or were saved in a wrong encoding (no "é" at
    all); the builder leaves out a text with fewer than one "é" in 2,000 characters.
- Texts: the robot policy's `robot/harvest` endpoint now answers 404. The policy also points to mirrors, and
  `MIRRORS.ALL` lists `https://gutenberg.pglaf.org/`, run by Project Gutenberg, "including cache/generated
  files".
  - Each text is `https://gutenberg.pglaf.org/cache/epub/<n>/pg<n>.txt`, a UTF-8 file whose address comes
    from the catalog number, so no HTML is read.
  - The mirror sends it gzipped on request; 550 KB unpacked on average over 12 samples.
  - 2 s between requests, as the policy's `wget -w 2`.
  - Strip everything up to `*** START OF THE PROJECT GUTENBERG EBOOK … ***`, from `*** END OF …` on, and the
    leading `Produced by …` lines.
  - Measured on the first 30 "Romans": 0.7 MB of database per book (sentences and FTS5 index), so about
    1.05 GB for the 1,496 novels; a minute and a half for the 30.
- Credit and links: the permission page says "No permission is needed to credit Project Gutenberg as the
  source" and that non-commercial use of the name needs none. It asks for links to a book's landing page: ↗
  goes to `https://www.gutenberg.org/ebooks/<n>`.
- Wartime extensions (checked on 2026-12-20):
  - The ordinary ones (CPI L123-8, L123-9) fall within the 70 years: Cour de cassation, 1re civ., 27 February
    2007, Monet and Boldini.
  - The 30 years of the authors "morts pour la France" (L123-10) remain, and no court has said whether they add to
    the 70. They are counted on top of them: such an author must have died in or before the current year − 101.
    Those who died before 1926 are past that already.
  - `MORTS_POUR_LA_FRANCE` (surname, year of death) lists the others: the 21 authors "encore sous droits" of
    Wikisource's `Aide:Auteurs_morts_pour_la_France` (revision of 2026-09-26), and Jean Prévost and Jean Cavaillès,
    killed in 1944, whose status was not confirmed, as a precaution.
  - With the catalog of 2026-12-20, none of them is among the books chosen (3,181, unchanged), and no namesake is
    caught. Saint-Exupéry is the closest case: *Vol de nuit* (1931) enters the US public domain in 2027.

## Tatoeba

- `https://downloads.tatoeba.org/exports/per_language/fra/fra_sentences_detailed.tsv.bz2`: 14,975,488 bytes,
  `https://downloads.tatoeba.org/exports/user_languages.tar.bz2`: 844,138 bytes, and
  `https://downloads.tatoeba.org/exports/per_language/fra/fra_sentences_base.tsv.bz2`: 3,948,726 bytes (checked on
  2026-12-20). All are regenerated every Saturday at 6:30 UTC (downloads page), so no fixed checksum: size from
  Content-Length, ETag for updates, Range supported. The first two are links of the downloads page, the third the
  French part of its "Original and Translated Sentences" (`sentences_base.tar.bz2`), in the same folder as the first;
  no HTML is read.
- `fra_sentences_detailed.tsv`: `id lang text username added modified`, `\N` for none; 733,359 sentences.
  `user_languages.csv` (in the tar): `lang skill username details`, the skill from 0 to 5.
  `fra_sentences_base.tsv`: `id base`, 733,769 lines; the base, in the downloads page's words: zero, "The sentence
  is original, not a translation of another"; a number, "The id of the sentence from which it was translated";
  `\N`, "Unknown (rare)". 146,140 originals, 564,634 translations, 22,995 unknown.
- Kept: the sentences of a member who gives French at level 5 (native): 513,696 sentences of 1,780 members, and of
  those only the originals: 104,983 sentences of 223 members. Left out, 408,713: 392,784 translations and 15,929 of
  unknown origin. None without a member (408), since the licence asks to name each author.
- Licence (downloads page): "These files are released under CC BY 2.0 FR"; some sentences are also CC0. Terms
  of use §6.5: "in the case of a CC-BY license, it is your responsibility to quote the author of the sentence":
  each sentence shows its member and ↗ to `https://tatoeba.org/fr/sentences/show/<id>`. §6.6 forbids
  contributing copyrighted content. SPDX lists no CC BY 2.0 FR: `LicenseRef-CC-BY-2.0-FR`.
- Automated clients: §8.4 forbids an automated use that overloads the site; two files, 1 s apart.
- Measured on 2026-12-20: built in a few seconds on a desktop computer, 16 MB.

## Google Books Ngram

- `https://storage.googleapis.com/books/ngrams/books/20200217/fre/` (also over http):

  | File | Bytes | MD5 (`x-goog-hash`) |
  |---|---|---|
  | `totalcounts-1` | 13,406 | `3d09d82fa3b38c2e9ebecdd1efce112d` |
  | `1-00000-of-00006.gz` | 535,827,893 | `690e3d6068dd255e5b3523e4b9a19415` |
  | `1-00001-of-00006.gz` | 865,432,045 | `28282df0afaa2e64595af7991638fa7b` |
  | `1-00002-of-00006.gz` | 844,074,632 | `feeb914ae8b1e74b32d45893207b3f42` |
  | `1-00003-of-00006.gz` | 878,235,945 | `ba78b05a65b24d987670820ebe17788b` |
  | `1-00004-of-00006.gz` | 965,153,546 | `d9dc86cc80bd7a5281ba7ff17ad9d157` |
  | `1-00005-of-00006.gz` | 1,175,184,377 | `529b0479f978576324a37451ff2ca890` |

- Lines: `ngram<TAB>year,match,volume<TAB>…`. Many are tagged `_NOUN` or are numbers; 3.5× unpacked (~18 GB).
- Measured on 2026-12-19: the whole build took about 6 minutes on a desktop computer (download at about 25 MB/s,
  each file read in about a minute); 120,354 of Lexique's forms found; database of 63 MB. The shares rise after
  2010 for many words: the corpus itself changes then (its yearly totals double between 2010 and 2016).
  `totalcounts-1`: tab-separated `year,match,page,volume`.
- Licence on datasetsv3.html: "This compilation is licensed under a Creative Commons Attribution 3.0
  Unported License".
- No terms for automated download (a public bucket).

## Left out, and why

- Littré (XMLittré, François Gannaz): `bitbucket.org/Mytskine/xmlittre-data` answers 410 Gone, and the old
  `francois.gannaz.free.fr` no longer resolves. The XML is CC BY-SA 3.0, the text public domain
  (littre.org/faq). A lawful copy exists (`github.com/funkypitt/xmlittre-data`, Gannaz's commits up to
  2017-11-16), but it is not an official distribution point.
- Morphalou (CNRTL): left out by the maintainer's choice.
- JeuxDeMots: licence not established; not examined further.
- Gutenberg's website pages, and its harvest endpoint (404).
- Not examined: the Wikisource API, Lingua Libre recordings, the Dictionnaire des francophones (CC BY-SA 4.0),
  the Hunspell French dictionary (MPL-2.0).
