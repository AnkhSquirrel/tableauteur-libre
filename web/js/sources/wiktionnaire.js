// The Wiktionnaire (resource "wiktionnaire", built from wiktextract's extract): its entries for the word in
// Définition, its synonyms by sense and its antonyms in Synonymes (synonym-list.js). The server sends them as JSON (tableauteur_libre/lookup/definition.py); they are drawn here as text,
// never as markup. Quotations keep their reference, as the Wiktionnaire shows them.
import { lookup } from "../api.js";
import { loadSynonyms, renderSynonyms } from "./synonym-list.js";
import { go } from "../nav.js";
import { button, el } from "../util/ui.js";

const EXAMPLES_SHOWN = 2;  // per sense; the others fold under "Autres exemples"

// `text` with its parts in bold (the word, in an example): offsets [[start, end]] in code points.
function emphasised(text, bold = []) {
  const chars = Array.from(text);
  const out = [];
  let at = 0;
  for (const [start, end] of [...bold].sort((a, b) => a[0] - b[0])) {
    if (start < at || end <= start) continue;
    if (start > at) out.push(chars.slice(at, start).join(""));
    out.push(el("b", "", chars.slice(start, end).join("")));
    at = end;
  }
  if (at < chars.length) out.push(chars.slice(at).join(""));
  return out;
}

function example(ex) {
  const li = el("li", "def-example");
  const quote = el("q", "quote");
  quote.append(...emphasised(ex.text, ex.bold));
  li.append(quote);
  if (ex.translation) li.append(el("span", "def-translation", ` (${ex.translation})`));
  if (ex.ref) li.append(el("cite", "def-ref", ` — ${ex.ref}`));
  return li;
}

function examples(list) {
  const ul = el("ul", "def-examples");
  ul.append(...list.slice(0, EXAMPLES_SHOWN).map(example));
  if (list.length <= EXAMPLES_SHOWN) return ul;
  const more = el("details", "def-more");
  const rest = el("ul", "def-examples");
  rest.append(...list.slice(EXAMPLES_SHOWN).map(example));
  const n = list.length - EXAMPLES_SHOWN;
  more.append(el("summary", "", n > 1 ? `${n} autres exemples` : "Un autre exemple"), rest);
  return [ul, more];
}

function sense(s) {
  const li = el("li", "def-sense");
  if (s.labels.length) li.append(el("span", "def-labels", `(${s.labels.join(", ")}) `));
  li.append(el("span", "def-gloss", s.gloss));
  if (s.note) li.append(el("p", "def-note", s.note));
  if (s.examples) li.append(...[examples(s.examples)].flat());
  return li;
}

// The senses, numbered; a sub-sense (depth 1, 2) in a list under the sense before it.
function senses(list) {
  const top = el("ol", "def-senses");
  const stack = [top];
  for (const s of list) {
    while (stack.length > s.depth + 1) stack.pop();
    while (stack.length < s.depth + 1) {
      const parent = stack[stack.length - 1].lastElementChild || stack[stack.length - 1].appendChild(el("li", "def-sense"));
      const sub = el("ol", "def-senses def-sub");
      parent.append(sub);
      stack.push(sub);
    }
    stack[stack.length - 1].append(sense(s));
  }
  return top;
}

function entry(e) {
  const art = el("article", "def-entry");
  const head = el("h3", "def-head");
  head.append(el("span", "def-word", e.word), el("span", "def-pos", [e.title, ...e.tags].join(", ")));
  if (e.ipa.length) head.append(el("span", "def-ipa", e.ipa.slice(0, 2).join(" ou ")));
  art.append(head, senses(e.senses));
  if (e.notes.length) {
    const notes = el("div", "def-notes");
    notes.append(el("h4", "", "Notes"), ...e.notes.map(n => el("p", "", n)));
    art.append(notes);
  }
  return art;
}

// "maisons : Pluriel de maison.", the word it is a form of a button that searches it.
function formLine(f) {
  const p = el("p", "def-form");
  const at = f.gloss.lastIndexOf(f.lemma);
  if (at < 0) {
    p.append(el("b", "", f.form), ` : ${f.gloss} `, button("def-lemma", f.lemma, () => go(f.lemma)));
  } else {
    p.append(el("b", "", f.form), ` : ${f.gloss.slice(0, at)}`, button("def-lemma", f.lemma, () => go(f.lemma)),
      f.gloss.slice(at + f.lemma.length));
  }
  return p;
}

export const WIKTIONNAIRE_DEF = {
  name: "Wiktionnaire",
  resource: "wiktionnaire",
  load: ({ word }) => lookup("definition", { w: word }),
  render(data) {
    const root = el("div", "def");
    root.append(...data.forms.map(formLine), ...data.entries.map(entry));
    return root;
  },
  link: (query, data) => data?.url || `https://fr.wiktionary.org/wiki/${encodeURIComponent(query.word.replace(/ /g, "_"))}`,
};

const pageOf = word => `https://fr.wiktionary.org/wiki/${encodeURIComponent(word.replace(/ /g, "_"))}`;

export const WIKTIONNAIRE_SYN = {
  name: "Wiktionnaire",
  resource: "wiktionnaire",
  load: query => loadSynonyms("wiktionnaire", query),
  render: renderSynonyms,
  link: (query, data) => data?.url || pageOf(query.word),
};
