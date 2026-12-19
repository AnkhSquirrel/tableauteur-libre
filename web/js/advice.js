// The répertoire de conseils (the closed book left of the gear): every piece of advice the page gives on a word
// searched (poor words, present participles, adverbs in "-ment", paronyms, criticised uses: poor.js, rewrites.js,
// confusions.js) and the uses of the tenses (tenses.js), to read without searching a word. A window under the
// header, one tab per kind, none open at first (a click on the open one closes it), each piece of advice folded
// (<details>) and drawn as in its bubble (advice-body.js); a field filters them all, accents or not. It is a popover:
// the browser closes it on Escape or a click elsewhere. Built when first opened; nothing is asked of the server.
import { paronymBody, poorBars, rewriteBody, tenseBody } from "./advice-body.js";
import { misuseList, paronymGroups } from "./confusions.js";
import { go } from "./nav.js";
import { poorTip, poorWords } from "./poor.js";
import { ADVERB, PARTICIPLE, rewritesOf } from "./rewrites.js";
import { tenseUsages } from "./tenses.js";
import { norm, plain } from "./util/text.js";
import { button, el, segmented } from "./util/ui.js";

// Narrow screens, same width as css/responsive.css: the filter does not take the focus there, which would open
// the on-screen keyboard.
const NARROW = matchMedia("(max-width: 900px)");

const box = document.getElementById("advice-box");
const close = () => { if (box.matches(":popover-open")) box.hidePopover(); };
const name = text => el("b", "advice-name", text);
const words = group => [group.word, ...group.others].map(([w]) => w);

// One piece of advice, folded. `head`: what its line shows first; `sum`: then, cut to one line, and hidden once
// unfolded, where the body says it again; `body`: the text of its bubble; `search`: the words that the buttons of
// its last line search.
function entry({ head, sum = "", body, search = [], open = false }) {
  const item = el("details", "advice-entry");
  item.open = open;
  const line = el("summary");
  line.append(...head);
  if (sum) line.append(el("span", "advice-sum", sum));
  item.append(line, ...body);
  if (search.length) {
    const last = el("p", "advice-search", "Chercher :");
    last.append(...search.map(w => button("advice-word", w, () => { close(); go(w); })));
    item.append(last);
  }
  return item;
}

// The tabs. `groups()`: [[heading, or "", [entry, ...]], ...]; `kind`: the colour of the kind, as its line above
// Définition (css/base.css).
const TABS = [
  { key: "poor", title: "Mots pauvres", kind: "poor",
    intro: "Des verbes et des noms si généraux qu'ils disent peu de chose : un mot plus précis rend souvent la " +
      "phrase plus vive. Plus il y a de barres, plus le mot est à remplacer. Chaque conseil propose des façons de " +
      "récrire la phrase, puis les cas où le mot est le bon.",
    groups: () => [["verb", "Verbes"], ["noun", "Noms"]].map(([kind, heading]) => [heading,
      poorWords().filter(p => p.kind === kind && rewritesOf(p.word)).map(p => {
        const rewrites = rewritesOf(p.word);
        const bars = poorBars(p);
        bars.title = poorTip(p);
        return entry({ head: [name(p.word), bars], sum: rewrites.sum, body: rewriteBody(rewrites), search: [p.word] });
      })]) },
  { key: "participle", title: "Participe présent", kind: "poor",
    intro: "Un participe présent de temps en temps passe inaperçu ; plusieurs à la suite alourdissent la phrase. " +
      "Voici comment s'en passer, et quand le garder.",
    groups: () => [["", [entry({ head: [name("Remplacer un participe présent")], body: rewriteBody(PARTICIPLE),
      open: true })]]] },
  { key: "adverb", title: "Adverbes en « -ment »", kind: "poor",
    intro: "De même pour les adverbes en « -ment » : utiles quand rien ne les remplace, ils affaiblissent souvent " +
      "le verbe qu'ils devaient renforcer.",
    groups: () => [["", [entry({ head: [name("Remplacer un adverbe en « -ment »")], body: rewriteBody(ADVERB),
      open: true })]]] },
  { key: "paronyms", title: "Paronymes", kind: "confuse",
    intro: "Des mots proches par la forme, souvent pris l'un pour l'autre, chacun avec son sens et un exemple.",
    groups: () => [["", paronymGroups().map(group =>
      entry({ head: [name(words(group).join(" · "))], body: paronymBody(group), search: words(group) }))]] },
  { key: "misuses", title: "Emplois critiqués", kind: "confuse",
    intro: "Des tours répandus que les ouvrages sur le bon usage déconseillent, et ce qu'on écrit à la place. La " +
      "dernière ligne dit quand l'emploi passe, ou ce qui reste correct. Dans un dialogue, ces tours peuvent " +
      "être justes : ils font parler le personnage.",
    groups: () => [["", misuseList().map(([word, misuse]) => entry({
      head: [name(`« ${misuse.expr} »`), ...(misuse.sense ? [el("span", "advice-sense", misuse.sense)] : [])],
      sum: misuse.sum, body: rewriteBody(misuse), search: [word] }))]] },
  { key: "tenses", title: "Emplois des temps", kind: "",
    intro: "Quand employer chaque temps, mode par mode. La voix passive emploie les temps de la même façon. Dans " +
      "Conjugaison, le « ? » du temps choisi en donne le résumé.",
    groups: () => tenseUsages().map(([mood, tenses]) => [mood,
      tenses.map(([tense, usage]) => entry({ head: [name(tense)], sum: usage.sum, body: tenseBody(usage) }))]) },
];

let tab = null;  // the tab shown while the filter is empty, none at first; kept from one opening to the next
let view = null;  // what build() made

function build() {
  const filter = el("input", "advice-filter");
  filter.type = "search";
  filter.placeholder = "Filtrer les conseils";
  filter.setAttribute("aria-label", "Filtrer les conseils");
  filter.spellcheck = false;
  filter.autocomplete = "off";
  const shut = button("advice-close", "✕", close);
  shut.setAttribute("aria-label", "Fermer");
  shut.title = "Fermer";
  const head = el("div", "advice-head");
  head.append(el("h2", "advice-title", "Répertoire de conseils"), filter, shut);

  // A click on a tab while filtering empties the filter; on the tab open, closes it.
  const tabs = segmented("Rubriques", TABS.map(t => ({ key: t.key, text: t.title })), tab, key => {
    tab = key === tab && !filter.value ? null : key;
    filter.value = "";
    show();
  });
  tabs.classList.add("advice-tabs");

  // Each tab's section: its title (shown while filtering, above what it found), its introduction (otherwise), its
  // groups. `text`: what the filter looks in.
  const sections = TABS.map(t => {
    const section = el("section", "advice-kind");
    if (t.kind) section.dataset.kind = t.kind;
    section.append(el("h3", "advice-kind-title", t.title), el("p", "advice-intro", t.intro));
    const groups = t.groups().map(([heading, entries]) => {
      const group = el("div", "advice-group");
      if (heading) group.append(el("h4", "", heading));
      group.append(...entries);
      return { el: group, entries: entries.map(e => ({ el: e, text: norm(plain(e.textContent)) })) };
    });
    section.append(...groups.map(g => g.el));
    return { key: t.key, el: section, groups };
  });
  const none = el("p", "advice-none");
  none.setAttribute("role", "status");
  const list = el("div", "advice-list");
  list.append(...sections.map(s => s.el), none);
  box.append(head, tabs, list);
  filter.addEventListener("input", () => show());
  view = { filter, tabs, sections, none, list };
}

// The tab chosen, or, for a text in the filter, what every tab has with it; a single piece found is unfolded. With
// neither, only the tabs: the window is as short as they are.
function show() {
  const { filter, tabs, sections, none, list } = view;
  const q = norm(plain(filter.value));
  box.classList.toggle("filtering", Boolean(q));
  list.hidden = !q && !tab;
  tabs.querySelectorAll("button").forEach((b, i) => b.setAttribute("aria-pressed", String(!q && TABS[i].key === tab)));
  const found = [];
  for (const s of sections) {
    let count = 0;
    for (const g of s.groups) {
      const hits = g.entries.filter(e => !q || e.text.includes(q));
      for (const e of g.entries) e.el.hidden = !hits.includes(e);
      g.el.hidden = !hits.length;
      count += hits.length;
      if (q) found.push(...hits);
    }
    s.el.hidden = q ? !count : s.key !== tab;
  }
  if (found.length === 1) found[0].el.open = true;
  none.textContent = q && !found.length ? `Aucun conseil ne contient « ${filter.value.trim()} ».` : "";
  list.scrollTop = 0;
  place();
}

// Under the header, its right edge with the gear's. While it shows advice, as high as the window allows (fixed: a
// shorter tab does not make it jump); with the tabs only, as high as they are. The width is in css/base.css.
function place() {
  const top = document.querySelector("header").getBoundingClientRect().bottom + 6;
  const gear = document.getElementById("settings").getBoundingClientRect();
  box.style.top = `${top}px`;
  box.style.right = `${Math.max(10, document.documentElement.clientWidth - gear.right)}px`;
  box.style.height = view?.list.hidden ? "" : `${Math.min(720, innerHeight - top - 10)}px`;
}

export function setupAdvice() {
  box.addEventListener("beforetoggle", e => {
    if (e.newState !== "open") return;
    if (!view) {
      build();
      show();
    }
    place();
  });
  box.addEventListener("toggle", e => {
    if (e.newState === "open" && !NARROW.matches) view.filter.focus();
  });
  window.addEventListener("resize", () => { if (box.matches(":popover-open")) place(); });
  // It covers the panels: closed by a search, and by the search box taking the focus (a letter typed outside the
  // filter goes there, see typeToSearch in nav.js, and its suggestions would be under the window).
  window.addEventListener("hashchange", close);
  document.getElementById("q").addEventListener("focus", close);
}
