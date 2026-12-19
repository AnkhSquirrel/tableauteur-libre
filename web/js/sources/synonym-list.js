// What the three sources of Synonymes share (thesaurus.js, wiktionnaire.js, wolf.js): the question to the server
// (tableauteur_libre/lookup/synonyms.py) and the drawing. At the top, the closest synonyms ranked with bars, scaled
// to the first (the number of cliques each belongs to); then every synonym by meaning; then the antonyms. A click on
// a word searches it.
import { lookup } from "../api.js";
import { go } from "../nav.js";
import { rankingList } from "../util/ranking.js";
import { button, el } from "../util/ui.js";

// The word's synonyms in `source`; for a form the source lacks ("maisons"), its lemma's, said in the header.
export async function loadSynonyms(source, { word, info }) {
  const data = await lookup("synonyms", { w: word, source, lemma: info?.lemma || "" });
  if (data && data.word !== word) data.note = `${word} → ${data.word}`;
  return data;
}

const wordButton = (w, labels) => {
  const b = button("syn-word", w, () => go(w));
  if (labels?.length) b.title = labels.join(", ");
  return b;
};

function words(list, labels = {}) {
  const line = el("p", "syn-line");
  list.forEach((w, i) => {
    if (i) line.append(", ");
    line.append(wordButton(w, labels[w]));
    if (labels[w]?.length) line.append(el("span", "syn-labels", ` (${labels[w].join(", ")})`));
  });
  return line;
}

export function renderSynonyms(data) {
  const root = el("div", "syn");
  // The bars only when they say something: with every score equal (a source whose synonyms seldom list each
  // other), the list below is enough.
  if (new Set(data.closest.map(r => r.score)).size > 1) {
    const tip = r => `${r.word} : dans ${r.score} clique${r.score > 1 ? "s" : ""} sur les synonymes du mot`;
    root.append(el("h3", "", "Les plus proches"), rankingList(data.closest, { tip }));
  }
  root.append(el("h3", "", data.groups.length > 1 ? "Par sens" : "Tous les synonymes"));
  for (const g of data.groups) {
    const group = el("div", "syn-group");
    if (g.label) group.append(el("p", "syn-sense", g.label));
    group.append(words(g.words, data.labels));
    root.append(group);
  }
  if (data.antonyms.length) root.append(el("h3", "", "Antonymes"), words(data.antonyms));
  return root;
}
