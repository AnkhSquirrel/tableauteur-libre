// The panels, in the order app.js places them, and the resources that feed each. `sources`: by default preference
// (sources/README.md), reordered in Paramètres → Sources. `collapsible`: the panel folds into a strip when it has
// nothing for the word. `focus`: the shortcut the panel opens on.
import { GUTENBERG_AROUND, WIKTIONNAIRE_AROUND } from "./sources/around.js";
import { GUTENBERG_EX } from "./sources/gutenberg.js";
import { NGRAM_USAGE } from "./sources/ngram.js";
import { TATOEBA_EX } from "./sources/tatoeba.js";
import { THESAURUS } from "./sources/thesaurus.js";
import { VERBISTE } from "./sources/verbiste.js";
import { WIKTIONNAIRE_DEF, WIKTIONNAIRE_EX, WIKTIONNAIRE_SYN } from "./sources/wiktionnaire.js";
import { WOLF } from "./sources/wolf.js";

export const PANELS = [
  { id: "def", title: "Définition", resources: ["wiktionnaire"], sources: [WIKTIONNAIRE_DEF] },
  { id: "around", title: "Autour du mot", resources: ["gutenberg", "wiktionnaire"],
    sources: [GUTENBERG_AROUND, WIKTIONNAIRE_AROUND] },
  { id: "syn", title: "Synonymes", resources: ["thesaurus", "wiktionnaire", "wolf"],
    sources: [THESAURUS, WIKTIONNAIRE_SYN, WOLF] },
  { id: "usage", title: "Usage", resources: ["ngram"], sources: [NGRAM_USAGE] },
  // Opens on the passé simple, the tense of narration; then on the tense last clicked (toc.js).
  { id: "conj", title: "Conjugaison", resources: ["verbiste"], sources: [VERBISTE], collapsible: true,
    focus: { mood: "indicatif", tense: "passe-simple" } },
  { id: "ex", title: "Exemples", resources: ["gutenberg", "wiktionnaire", "tatoeba"],
    sources: [GUTENBERG_EX, WIKTIONNAIRE_EX, TATOEBA_EX] },
];

// The resource every search needs first: it says whether a word exists, and what to search for it.
export const BASE = "lexique";
