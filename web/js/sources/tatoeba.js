// Tatoeba (resource "tatoeba"), in Exemples: sentences written by its members that use the word, or the forms of the
// tense chosen in Conjugaison, each with its author (CC BY asks to name them) and a link to its page.
import { lookup } from "../api.js";
import { excerptItem, formsOf, howMany, outLink, renderExcerpts } from "./excerpts.js";

const ask = (query, offset = 0) => lookup("tatoeba", { w: query.word, f: formsOf(query), offset });

function sentence(ex) {
  const { li, ref } = excerptItem(ex);
  ref.append(`${ex.user}, Tatoeba `, outLink(ex.url, "La phrase sur tatoeba.org"));
  return li;
}

export const TATOEBA_EX = {
  name: "Tatoeba",
  resource: "tatoeba",
  load: query => ask(query),
  render: (data, query) => renderExcerpts(data, query, {
    ask: offset => ask(query, offset), item: sentence,
    count: d => howMany(d.total, d.capped, "phrase", "phrases"),
  }),
};
