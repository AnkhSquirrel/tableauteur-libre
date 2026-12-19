// The thesaurus of Dicollecte (resource "thesaurus"), in Synonymes: its synonyms, without meanings, grouped by the
// cliques they form (synonym-list.js).
import { loadSynonyms, renderSynonyms } from "./synonym-list.js";

export const THESAURUS = {
  name: "Dictionnaire des synonymes",
  resource: "thesaurus",
  load: query => loadSynonyms("thesaurus", query),
  render: renderSynonyms,
};
