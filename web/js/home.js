// The home page, in place of the panels while no word is searched (app.js, showHome): what the server
// knows of the searches, drawn from the answers history.js gets (onHistory). Nothing more is asked.
// Two cards: "Statistiques" (numbers, the most searched words, the poor words searched: poor.js) and
// "Historique" (the history, then the words counted that it no longer has). A click on a word searches it.
// Before them, while a resource is missing, the card of the resource manager (resources.js, `setFirstRun`).
import { poorBars } from "./advice-body.js";
import { historyWord, onHistory } from "./history.js";
import { go } from "./nav.js";
import { poorOf, poorTip } from "./poor.js";
import { el } from "./util/ui.js";

const RANKED = 10;  // words in each ranking
const OTHERS = 30;  // words counted but out of the history, shown

const home = document.getElementById("home");
const panels = document.getElementById("panels");
let data = null;  // { words, counts } of history.js's last change; null before the server's first answer
let top = null;  // the resource manager's card (resources.js), shown first while a resource is missing

const number = n => n.toLocaleString("fr-FR");
const percent = (part, whole) => `${Math.round(100 * part / whole)}\u202f%`;
const searches = n => `${number(n)} recherche${n > 1 ? "s" : ""}`;

// A number and what it counts. `tip`: how it is worked out.
function tile(value, label, tip = "") {
  const t = el("div", "home-tile");
  t.append(el("span", "home-value", value), el("span", "home-label", label));
  if (tip) t.title = tip;
  return t;
}

// The class giving a word its colour (css/base.css), as in the history: verbs, other words, or none if not known.
const kindClass = verb => verb === null || verb === undefined ? "" : verb ? "hist-verb" : "hist-other";

// `rows`: [{ word, count, verb, extra? }], the most searched first; each with a bar scaled to the first.
// `extra`: an element shown after the word (the level of a poor word), in a column of its own (`className`).
function ranking(rows, className = "") {
  const list = el("ol", `home-ranking ${className}`.trim());
  const max = rows.length ? rows[0].count : 1;
  for (const { word, count, verb, extra } of rows) {
    const li = el("li", kindClass(verb));
    const name = el("button", "home-rank-word", word);
    name.type = "button";
    name.dataset.word = word;
    name.title = `Chercher « ${word} »`;
    const bar = el("span", "home-bar");
    bar.setAttribute("aria-hidden", "true");
    bar.append(el("span"));
    bar.firstChild.style.setProperty("--w", `${Math.max(2, Math.round(100 * count / max))}%`);
    const n = el("span", "home-count", number(count));
    n.title = searches(count);
    li.append(name, ...(extra ? [extra] : []), bar, n);
    list.append(li);
  }
  return list;
}

const heading = text => el("h3", "", text);
const message = text => el("p", "home-msg", text);

// The words counted, the most searched first; with the same count, the history's first, the newest before.
function byCount(words, counts) {
  const rank = new Map(words.map((w, i) => [w.word, i]));
  const at = word => rank.has(word) ? rank.get(word) : words.length;
  return [...counts].sort(([a, x], [b, y]) => y - x || at(a) - at(b)).map(([word, count]) => ({ word, count }));
}

function statsCard(words, counts, ranked, kinds) {
  const card = el("section", "home-card");
  card.append(el("h2", "", "Statistiques"));
  if (!counts.size) {
    card.append(message("Les recherches ne sont pas comptées sur ce serveur."));
    return card;
  }
  const total = ranked.reduce((sum, r) => sum + r.count, 0);
  const known = words.filter(w => w.verb !== null);
  const verbs = known.filter(w => w.verb).length;
  const poor = ranked.filter(r => poorOf(r.word));
  const poorTotal = poor.reduce((sum, r) => sum + r.count, 0);
  const tiles = el("div", "home-tiles");
  tiles.append(
    tile(number(total), "Recherches", "Chaque recherche d’un mot, depuis tous les navigateurs"),
    tile(number(counts.size), "Mots différents"),
    tile(known.length ? percent(verbs, known.length) : "—", "Verbes",
      `${number(verbs)} sur les ${number(known.length)} mots de l’historique dont la nature est connue`),
    tile(total ? percent(poorTotal, total) : "—", "Mots pauvres",
      `${searches(poorTotal)} de mots pauvres sur ${number(total)}`));
  card.append(tiles, heading("Les plus cherchés"),
    ranking(ranked.slice(0, RANKED).map(r => ({ ...r, verb: kinds.get(r.word) }))));
  if (poor.length) {
    card.append(heading("Mots pauvres les plus cherchés"), ranking(poor.slice(0, RANKED).map(r => {
      const level = poorOf(r.word);
      const bars = poorBars(level);
      bars.title = poorTip(level);
      return { ...r, verb: kinds.get(r.word) ?? (level.kind === "verb"), extra: bars };
    }), "poor"));
  }
  return card;
}

function historyCard(words, counts, ranked) {
  const card = el("section", "home-card");
  card.append(el("h2", "", "Historique"), heading("Derniers mots"));
  const own = new Set(words.map(w => w.word));
  if (words.length) {
    const list = el("div", "home-words");
    list.append(...words.map(w => historyWord(w, counts.get(w.word) || 0)));
    card.append(list);
  } else {
    card.append(message("L’historique est vide."));
  }
  const others = ranked.filter(r => !own.has(r.word)).slice(0, OTHERS);
  if (others.length) {
    const list = el("div", "home-words");
    list.append(...others.map(r => historyWord({ word: r.word, verb: null }, r.count)));
    card.append(heading("À redécouvrir"), list);
  }
  return card;
}

function render() {
  if (home.hidden) return;
  const first = top ? [top] : [];
  if (!data) {
    home.replaceChildren(...first);
    return;
  }
  const { words, counts } = data;
  if (!words.length && !counts.size) {
    home.replaceChildren(...first, el("p", "home-msg home-empty", "Aucune recherche pour l’instant : tapez un mot ci-dessus."));
    return;
  }
  const ranked = byCount(words, counts);
  const kinds = new Map(words.filter(w => w.verb !== null).map(w => [w.word, w.verb]));
  home.replaceChildren(...first, statsCard(words, counts, ranked, kinds), historyCard(words, counts, ranked));
}

// The card shown before the others (null for none). It is the caller's: drawn again as it is.
export function setHomeTop(node) {
  top = node;
  render();
}

export function setupHome() {
  onHistory(change => {
    data = change;
    render();
  });
  home.addEventListener("click", e => {
    const b = e.target.closest("[data-word]");
    if (b) go(b.dataset.word);
  });
}

// The home page (true) or the panels (false).
export function showHome(on) {
  if (home.hidden === !on) return;
  home.hidden = !on;
  panels.hidden = on;
  render();
}
