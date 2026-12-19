// The panels, in the order app.js places them, and the resources that feed each: a panel without any of them
// installed names them, with a button that opens the resource manager. `sources`: the panel's sources, by
// default preference (sources/README.md; a panel without any yet waits for them); the settings menu ("Sources")
// orders those of a panel that has several. `collapsible`: the panel folds into a strip when it has nothing for the word.
import { WIKTIONNAIRE_DEF } from "./sources/wiktionnaire.js";

export const PANELS = [
  { id: "def", title: "Définition", resources: ["wiktionnaire"], sources: [WIKTIONNAIRE_DEF] },
  { id: "around", title: "Autour du mot", resources: ["gutenberg", "wiktionnaire"], sources: [] },
  { id: "syn", title: "Synonymes", resources: ["thesaurus", "wiktionnaire", "wolf"], sources: [] },
  { id: "usage", title: "Usage", resources: ["ngram"], sources: [] },
  { id: "conj", title: "Conjugaison", resources: ["verbiste"], sources: [], collapsible: true },
  { id: "ex", title: "Exemples", resources: ["gutenberg"], sources: [] },
];

// The resource every search needs first: it says whether a word exists, and what to search for it.
export const BASE = "lexique";
