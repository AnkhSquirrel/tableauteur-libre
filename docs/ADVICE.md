# Advice

The advice of Tableauteur Libre:
- the lines above Définition on the word searched: words it is often taken for, a criticised use of it, a present
  participle, an adverb in "-ment", a poor word;
- each line's "?" bubble;
- the uses of each tense, on the "?" of the tense chosen in Conjugaison;
- the Répertoire de conseils (the book in the header), which lists them all.

Everything is written into the page (`web/js/poor.js`, `rewrites.js`, `confusions.js`, `tenses.js`). Nothing is
fetched, and Lexique's answer to `/api/resolve` says what the word is: a present participle first of all, an
adverb in "-ment", its entry and its lemma.

## Rules for the texts (decided on 2026-12-19)

- Every text is written for this page. Nothing comes from the sites Tableauteur scraped (Larousse, Le Robert,
  Académie française, CNRTL, CRISCO, Bescherelle). The texts of the old project's `poor.js`, `rewrites.js`,
  `confusions.js` and `tenses.js` were not copied.
- Quotations come only from public-domain books, each credited where it is shown (see Sources).
- The poor words and their three levels are those of Tableauteur: generic lists that anyone could draw up.
- The criticised uses name no critic: the bubble says that a use is criticised, what to write instead, and when it
  passes.
- Facts any reference on French gives (the classic paronyms, the uses of the tenses) need no source.
- Usages that are Belgian, Swiss or Canadian rather than French are left out.

## Sources

| Source | Licence | Used for |
|---|---|---|
| Antoine Albalat (1856-1935), *L'Art d'écrire enseigné en vingt leçons* (1899) | public domain | être, avoir: rewrites quoted from the chapter on the auxiliaries; the participles hung "comme un chapelet" |
| Antoine Albalat, *Le Travail du style enseigné par les corrections manuscrites des grands écrivains* (1904) | public domain | Flaubert's corrections (faire, être, pouvoir, the adverbs "délicieusement" and "successivement"); "faire" and "mettre" as "verbes passe-partout"; Louis Veuillot (1813-1883) on two participles of Gautier and on "ces adverbes qui font plouf" |

Both were read on archive.org (`l-art-d-ecrire-enseigne-en-vingt-leco`, `letravaildustyle00alba`), and each
quotation was checked against the page scans.

## What the page holds

- **Poor words** (`poor.js`, `rewrites.js`): 22 verbs and 11 nouns in three levels, each with three to five
  rewrites and when to keep the word. Machin, bidule, trucmuche and schmilblick share the entry of truc. A poor
  word also has a "~" in the history, and the home page counts them.
- **Present participle, adverb in "-ment"** (`rewrites.js`): one entry each, for any word Lexique says is one.
- **Paronyms** (`confusions.js`): 74 groups, 152 words, each with its meaning and an example.
- **Criticised uses** (`confusions.js`): 51, by the word they are about; a search of that word, or of what is
  criticised ("au final"), shows the line.
- **Tenses** (`tenses.js`): 23 tenses of seven moods, by the ids of Conjugaison's shortcuts; the passive voice
  uses the active's.

To add a poor word, put it on a level in `poor.js` and give it an entry in `rewrites.js`. To add a paronym, add a
group to `PARONYMS`: a word may be in one group only.
