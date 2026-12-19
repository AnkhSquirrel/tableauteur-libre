// Project Gutenberg (resource "gutenberg"), in Exemples: sentences of public-domain books that use the word, or the
// forms of the tense chosen in Conjugaison (examples.js gives them as query.forms). At most two per book, the forms
// in bold, each with its author, title and a link to the book's page; "Plus d'exemples" asks for more books.
// "Romans | Tout" shows when the installed books are not only novels.
import { lookup } from "../api.js";
import { load, save } from "../util/storage.js";
import { button, el, emphasised, segmented } from "../util/ui.js";

const SCOPE_KEY = "scope.ex";
const SCOPES = [{ key: "romans", text: "Romans", title: "Seulement les romans et les nouvelles" },
                { key: "tous", text: "Tout", title: "Tous les livres installés" }];
let scope = load(SCOPE_KEY) === "tous" ? "tous" : "romans";

const ask = (query, offset = 0) => lookup("examples", {
  w: query.word, f: (query.forms || [query.word]).join("|"), romans: scope === "romans" ? 1 : 0, offset,
});

function excerpt(ex) {
  const li = el("li", "ex-item");
  li.append(el("q", "quote", ""), el("p", "ex-ref"));
  li.firstChild.append(...emphasised(ex.text, ex.marks));
  const ref = li.lastChild;
  ref.append(`${ex.authors}${ex.dates ? ` (${ex.dates})` : ""}, `, el("cite", "", ex.title), " ");
  const a = el("a", "ex-link", "↗");
  a.href = ex.url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.title = "La page du livre sur gutenberg.org";
  ref.append(a);
  return li;
}

function count(data) {
  const n = data.sentences.toLocaleString("fr-FR");
  const books = data.books.toLocaleString("fr-FR");
  return `${data.capped ? "Plus de " : ""}${n} phrase${data.sentences > 1 ? "s" : ""} dans ${books} livre${data.books > 1 ? "s" : ""}`;
}

export const GUTENBERG_EX = {
  name: "Project Gutenberg",
  resource: "gutenberg",
  load: query => ask(query),
  render(data, query) {
    const root = el("div", "ex");
    const head = el("div", "ex-head");
    const what = query.tense ? `${query.tense} : ${data.forms.join(", ")}` : `« ${data.word} »`;
    head.append(el("span", "ex-what", what));
    if (data.both) {
      head.append(segmented("Livres", SCOPES, scope, key => {
        scope = key;
        save(SCOPE_KEY, key);
        query.rerun?.();
      }));
    }
    root.append(head, el("p", "ex-count", data.excerpts.length ? count(data) : "Aucun exemple dans les romans."));
    const list = el("ol", "ex-list");
    list.append(...data.excerpts.map(excerpt));
    root.append(list);
    let next = data.next;
    if (data.more) {
      const more = button("ex-more", "Plus d'exemples", async () => {
        more.disabled = true;
        try {
          const page = await ask(query, next);
          if (!page) { more.remove(); return; }
          next = page.next;
          list.append(...page.excerpts.map(excerpt));
          if (page.more) more.disabled = false; else more.remove();
        } catch {
          more.disabled = false;
        }
      });
      root.append(more);
    }
    return root;
  },
};
