// What every source of Exemples draws: what is searched (the word, or the tense and its forms), how many sentences
// were found, the sentences with the forms in bold, each with its reference, and "Plus d'exemples" for the next page.
// `data`: { word, forms, more, next, excerpts }, as the server's lookups give it.
import { button, el, emphasised } from "../util/ui.js";

// A sentence with its forms in bold, and the line of its reference under it.
export function excerptItem(ex) {
  const li = el("li", "ex-item");
  const q = el("q");
  q.append(...emphasised(ex.text, ex.marks));
  const ref = el("p", "ex-ref");
  li.append(q, ref);
  return { li, ref };
}

export function outLink(url, title) {
  const a = el("a", "ex-link", "↗");
  a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.title = title;
  return a;
}

// `ask(offset)`: the page from `offset`, or null. `item(ex)`: one excerpt's <li>. `count(data)`: the line under the
// head. `controls`: an element for the head's right side, or null. `empty`: the line when the page has none.
export function renderExcerpts(data, query, { ask, item, count, controls = null, empty = "" }) {
  const root = el("div", "ex");
  const head = el("div", "ex-head");
  head.append(el("span", "ex-what", query.tense ? `${query.tense} : ${data.forms.join(", ")}` : `« ${data.word} »`));
  if (controls) head.append(controls);
  root.append(head, el("p", "ex-count", data.excerpts.length ? count(data) : empty));
  const list = el("ol", "ex-list");
  list.append(...data.excerpts.map(item));
  root.append(list);
  let next = data.next;
  if (data.more) {
    const more = button("ex-more", "Plus d'exemples", async () => {
      more.disabled = true;
      try {
        const page = await ask(next);
        if (!page) { more.remove(); return; }
        next = page.next;
        list.append(...page.excerpts.map(item));
        if (page.more) more.disabled = false; else more.remove();
      } catch {
        more.disabled = false;
      }
    });
    root.append(more);
  }
  return root;
}

// "Plus de 50 000 citations", "1 phrase": `n` things, `capped` if the search stopped before counting them all.
export function howMany(n, capped, one, many) {
  return `${capped ? "Plus de " : ""}${n.toLocaleString("fr-FR")} ${n > 1 ? many : one}`;
}

// The forms Exemples asks its sources for: those of the tense shown in Conjugaison, else the word.
export const formsOf = query => (query.forms || [query.word]).join("|");
