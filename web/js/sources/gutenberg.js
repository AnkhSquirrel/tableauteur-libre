// Project Gutenberg (resource "gutenberg"), in Exemples: sentences of public-domain books that use the word, or the
// forms of the tense chosen in Conjugaison (examples.js gives them as query.forms). At most two per book, the forms
// in bold, each with its author, title and a link to the book's page; "Plus d'exemples" asks for more books.
// "Romans | Tous" shows when the installed books are not only novels.
import { lookup } from "../api.js";
import { load, save } from "../util/storage.js";
import { el, segmented } from "../util/ui.js";
import { excerptItem, formsOf, howMany, outLink, renderExcerpts } from "./excerpts.js";

const SCOPE_KEY = "scope.ex";
const SCOPES = [{ key: "romans", text: "Romans", title: "Seulement les romans et les nouvelles" },
                { key: "tous", text: "Tous", title: "Tous les genres installés" }];
let scope = load(SCOPE_KEY) === "tous" ? "tous" : "romans";

const ask = (query, offset = 0) => lookup("examples", {
  w: query.word, f: formsOf(query), romans: scope === "romans" ? 1 : 0, offset,
});

function excerpt(ex) {
  const { li, ref } = excerptItem(ex);
  ref.append(`${ex.authors}${ex.dates ? ` (${ex.dates})` : ""}, `, el("cite", "", ex.title), " ",
    outLink(ex.url, "La page du livre sur gutenberg.org"));
  return li;
}

const count = data => `${howMany(data.sentences, data.capped, "phrase", "phrases")} dans `
  + howMany(data.books, false, "livre", "livres");

export const GUTENBERG_EX = {
  name: "Project Gutenberg",
  resource: "gutenberg",
  load: query => ask(query),
  render(data, query) {
    const controls = data.both ? segmented("Genres", SCOPES, scope, key => {
      scope = key;
      save(SCOPE_KEY, key);
      query.rerun?.();
    }) : null;
    return renderExcerpts(data, query, {
      ask: offset => ask(query, offset), item: excerpt, count, controls, empty: "Aucun exemple dans les romans.",
    });
  },
};
