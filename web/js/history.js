// The words searched, shown in the header: the server's list, the same for every browser,
// newest on the left; or (the button before them) the most searched of all those the
// server has counted. A click searches the word again.
// Verbs and other words have their own colour (css/base.css), a poor word (poor.js) a "~" on the top corner,
// and the number of searches, from 2, is on the bottom corner.
import { addToHistory, deleteHistory, getHistory } from "./api.js";
import { go } from "./nav.js";
import { poorOf, poorTip } from "./poor.js";
import { load, save } from "./util/storage.js";
import { button, el } from "./util/ui.js";

const ORDER_KEY = "tableauteur-libre.history.order";
const MAX = 30;  // words shown, and words of the history: HISTORY_MAX in tableauteur_libre/config.py

// The button's icon and text for the order in use.
const svg = paths => '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" ' +
  `stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
const ORDERS = {
  recent: {
    icon: svg('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>'),  // a clock
    label: "Historique : du plus récent au plus ancien. Cliquer pour trier du plus au moins cherché",
  },
  count: {  // an arrow down, beside shorter and shorter bars
    icon: svg('<path d="M6 4v16M3 17l3 3 3-3M12 6h9M12 12h6M12 18h3"/>'),
    label: "Historique : du plus au moins cherché. Cliquer pour trier du plus récent au plus ancien",
  },
};

let words = [];  // the history, newest first, whatever is shown. { word, verb }: verb is true, false, or null while not known
let shown = null;  // the word the panels show, if it is in the history
let counts = new Map();  // word -> number of searches, from the server's answers
let bar = null;
let order = load(ORDER_KEY) === "count" ? "count" : "recent";  // most searched first, or newest first
let queue = Promise.resolve();  // the requests for the history, one after the other
let pending = 0;  // of which not answered yet
let answered = false;  // the server has given the history once: before that, `words` and `counts` are not its own

// Sends a request for the history once those before it are answered, so the server makes the changes
// in order. Only the answer to the last one is shown: an earlier one would undo what is on screen. The promise
// rejects if the server does not answer.
function sync(request) {
  pending++;
  const job = queue.then(request);
  queue = job.then(answer => {
    if (!--pending) replace(answer);
  }, () => { pending--; });  // what is shown stays, until the next answer
  return job;
}

// A change, made here already: not waiting for the server to show it, nor to go on if it does not answer.
function send(request) {
  sync(request).catch(() => {});
}


// Redraws only for a new list or new counts: a button replaced between press and release loses the click.
// Without counts (the server could not read them), the last known ones stay.
function replace({ words: list, counts: known }) {
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  if (answered && same(list, words) && (!known || same([...known], [...counts]))) return;
  answered = true;
  words = list;
  if (known) counts = known;
  render();
}

// Back to this tab: another device may have searched meanwhile. Nothing to do while a request is under
// way: its answer will say.
function refresh() {
  if (!pending) send(getHistory);
}

const countOf = word => counts.get(word) || 0;  // 0: none, or not known

// The words to show, in order. By count, they are taken from all the words counted, not
// only the history's; with the same count, the history's come first, the newest before.
function shownWords() {
  if (order !== "count") return words;
  const own = new Set(words.map(w => w.word));
  const others = [...counts.keys()].filter(word => !own.has(word)).map(word => ({ word, verb: null }));
  return [...words, ...others].sort((a, b) => countOf(b.word) - countOf(a.word)).slice(0, MAX);
}

// The words already searched: the history's, newest first, then the others the server
// has counted, the most searched first.
export function knownWords() {
  return [...new Set([...words.map(w => w.word), ...counts.keys()])];
}

// A mark on a corner of a word's button. Hidden from screen readers: the button's title says it.
function corner(className, text) {
  const badge = el("span", className, text);
  badge.setAttribute("aria-hidden", "true");
  return badge;
}

// A word's button, as in the header and on the home page (home.js): its colour, its badges and its tooltip.
// `verb`: true, false, or null if not known; `count`: its number of searches, 0 if not known. A click on it
// searches nothing by itself: its container listens, and reads `data-word`.
export function historyWord({ word, verb }, count) {
  const b = button("hist-word", word);
  b.dataset.word = word;  // the button's text may also hold the badges
  if (verb !== null) b.classList.add(verb ? "hist-verb" : "hist-other");
  const poor = poorOf(word);
  if (poor) {
    b.dataset.poor = poor.level;
    b.append(corner("poor-badge", "~"));
  }
  const repeated = count > 1;  // a single search is not worth a mark
  if (repeated) b.append(corner("count-badge", String(count)));
  const title = [poor && poorTip(poor), repeated && `${count} recherches`].filter(Boolean).join("\n");
  if (title) b.title = title;
  return b;
}

const listeners = [];

// `fn({ words, counts })` is called whenever what is drawn changes, from the server's first answer on (even an
// empty one): the history, newest first, and the counts of the last answer (word -> number of searches).
// Neither is to be changed.
export function onHistory(fn) { listeners.push(fn); }

function render() {
  if (answered) for (const fn of listeners) fn({ words, counts });
  if (!bar) return;
  bar.replaceChildren(...shownWords().map(entry => {
    const b = historyWord(entry, countOf(entry.word));
    if (entry.word === shown) b.setAttribute("aria-current", "true");
    return b;
  }));
}

function showOrder(sorter) {
  const { icon, label } = ORDERS[order];
  sorter.innerHTML = icon;
  sorter.title = label;
  sorter.setAttribute("aria-label", label);
}

export function setupHistory() {
  bar = document.getElementById("history");
  if (!bar) return;
  send(getHistory);  // with the counts
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
  const sorter = document.getElementById("history-order");
  showOrder(sorter);
  sorter.addEventListener("click", () => {
    order = order === "count" ? "recent" : "count";
    save(ORDER_KEY, order);
    showOrder(sorter);
    render();  // with the counts already known: sorting does not change them
  });
  bar.addEventListener("click", e => {
    const b = e.target.closest(".hist-word");
    if (b) go(b.dataset.word);
  });
}

// Put `word` first, and one more search of it in the counts; a word already in the list moves to the front.
// `verb`: whether it is a verb (true or false), or null if not known: the word keeps the colour it has.
export function addHistory(word, verb = null) {
  const old = words.find(w => w.word === word);
  shown = word;
  words = [{ word, verb: verb ?? old?.verb ?? null }, ...words.filter(w => w !== old)].slice(0, MAX);
  render();
  send(() => addToHistory(word, verb));
}

// The panels show a word that is not added (Lexique does not have it).
export function noCurrent() {
  shown = null;
  render();
}

// Empties the history of every browser. Rejects if the server does not: the list stays.
export async function clearHistory() {
  await sync(deleteHistory);
}
