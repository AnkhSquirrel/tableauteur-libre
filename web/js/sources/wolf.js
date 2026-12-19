// WOLF (resource "wolf"), in Synonymes: the words sharing a synset with the word, one line per synset
// (synonym-list.js). Built automatically: the least sure of the three sources, last by default.
import { loadSynonyms, renderSynonyms } from "./synonym-list.js";

export const WOLF = {
  name: "WOLF",
  resource: "wolf",
  load: query => loadSynonyms("wolf", query),
  render: renderSynonyms,
};
