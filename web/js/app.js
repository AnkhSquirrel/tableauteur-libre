// Entry point: builds the panels, and runs a search whenever the URL hash changes. Lexique says first what a word
// is (GET /api/resolve): a conjugated form searches its verb, a word Lexique does not know asks no other panel,
// is not counted, and gets the close spellings. Each panel then asks its own sources, if their resources are
// installed; else it names them, with a button that opens the resource manager. Above Définition, the lines on
// the word typed: the verbs it is also a form of, then the advice (advice-lines.js).
import { adviceLines, hideAdvice, showAdvice } from "./advice-lines.js";
import { setupAdvice } from "./advice.js";
import { lookup } from "./api.js";
import { BASE, PANELS } from "./config.js";
import { setupCredits } from "./credits.js";
import { pickTense, startExamples } from "./examples.js";
import { addHistory, noCurrent, setupHistory } from "./history.js";
import { setHomeTop, setupHome, showHome } from "./home.js";
import { go, onSearch, typeToSearch, wordFromHash } from "./nav.js";
import { orderKey, refreshOrder } from "./order.js";
import { addNote, loadPanel, makePanel, resetPanel, showMissing, showMsg, skipPanel, waitPanel } from "./panel.js";
import { installedKey, isInstalled, nameOf, onResources, setupProgress } from "./progress.js";
import { homeCard, openManager, setupResources } from "./resources.js";
import { setupSettings } from "./settings.js";
import { state } from "./state.js";
import { setupSuggest } from "./suggest.js";
import { hideTips } from "./tip.js";
import { startUsage, synonymsShown } from "./usage.js";
import { cleanWord, plain, stripPronoun } from "./util/text.js";
import { button, el } from "./util/ui.js";

const TITLE = "Tableauteur Libre";
const input = document.getElementById("q");
const main = document.getElementById("panels");
const panels = PANELS.map(makePanel);
const byId = id => panels.find(p => p.spec.id === id);
const def = byId("def");
const conj = byId("conj");
const ex = byId("ex");
const syn = byId("syn");
const usage = byId("usage");
conj.onPick = pick => pickTense(ex, conj, pick);
syn.onShow = shown => synonymsShown(usage, shown);

// Above Définition: the verbs the word typed is also a form of, each a button that searches it.
const homoNote = el("div", "homo-note");
homoNote.setAttribute("role", "status");
homoNote.hidden = true;

const verbButtons = verbs => verbs.map(v => button("homo-verb", v, () => go(v)));

// Those of `info` (resolve's answer) other than `shown`, the word the panels show; hidden if none.
function showHomonyms(info, shown) {
  const verbs = info ? info.verbs.filter(v => plain(v) !== plain(stripPronoun(shown))) : [];
  homoNote.hidden = !verbs.length;
  if (!verbs.length) return;
  homoNote.replaceChildren(
    el("span", "", `« ${info.word} » est aussi une forme ${verbs.length > 1 ? "des verbes" : "du verbe"}`),
    ...verbButtons(verbs));
}

// No line above Définition: at a search's start, and when it stops on an error.
function hideLines() {
  homoNote.hidden = true;
  hideAdvice();
}

// Three columns: the lines on the word typed over the definition and the words around it; the synonyms over
// their usage; the conjugation over the examples.
const COLUMNS = [[homoNote, ...adviceLines, "def", "around"], ["syn", "usage"], ["conj", "ex"]];
for (const column of COLUMNS) {
  const col = el("div", "col");
  col.append(...column.map(part => typeof part === "string" ? byId(part).el : part));
  main.append(col);
}

// Narrow screens, where the panels are stacked: same width as css/responsive.css.
const NARROW = matchMedia("(max-width: 900px)");

// A panel none of whose sources can be asked: it names the resources it lacks, or says it is to come (its sources
// are not written yet).
function cannotAsk(p) {
  if (p.spec.used.some(s => isInstalled(s.resource))) return false;
  const needs = p.spec.resources.filter(r => !isInstalled(r));
  if (needs.length) showMissing(p, needs); else showMsg(p, `${p.spec.title} arrive dans une prochaine version.`);
  return true;
}

// A word Lexique does not know: the other panels ask nothing, the word is neither counted nor kept, and
// Définition offers the close spellings.
function stopSearch(word, close) {
  noCurrent();
  const text = `« ${word} » n'est pas dans le dictionnaire.`;
  for (const p of panels) if (p !== def) skipPanel(p, word, text);
  const offers = close.length ? [el("p", "panel-sub", "Vouliez-vous dire :"),
    el("div", "close-words")] : [];
  if (offers.length) offers[1].append(...close.map(w => button("close-word", w, () => go(w))));
  showMsg(def, `« ${word} » n'est pas dans Lexique.`, false, ...offers);
}

// The order of the sources, read once: another browser's choice applies here after a reload. Then
// only the choices made here change it (order.js).
const ordered = refreshOrder();
let shownOrder = "";  // the order of the sources in the last search (order.js)
let shownResources = null;  // the resources installed at the last search, null before any
let counted = "";  // the word it added to the history and the counts, if any

// Once the settings menu closes: if the order of the sources has changed, searches the word shown again.
function applyOrder() {
  if (state.word && orderKey() !== shownOrder) search(wordFromHash(), true);
}

// The address names no word: the home page in place of the panels. The searches under way are dropped.
function goHome() {
  ++state.token;
  if (state.word) input.value = "";  // at start-up, the box may already hold letters typed
  state.word = "";
  counted = "";
  shownResources = null;
  document.title = TITLE;
  noCurrent();
  hideLines();
  hideTips();
  for (const p of panels) resetPanel(p);
  showHome(true);
}

// The word the address names, or the home page.
function route() {
  const word = cleanWord(wordFromHash());
  if (word) search(word);
  else goHome();
}

// `again`: the same word searched again (the order of the sources, or the resources, changed). It is not
// counted twice, and the page does not scroll.
async function search(raw, again = false) {
  const typed = cleanWord(raw);
  if (!typed) return;
  showHome(false);
  input.value = typed;
  document.title = `${typed} · ${TITLE}`;
  state.word = typed;
  const token = ++state.token;
  if (!again) counted = "";
  if (NARROW.matches) input.blur();  // closes the on-screen keyboard
  if (document.activeElement === input) input.select();  // the next word typed replaces this one
  for (const p of panels) waitPanel(p);
  if (!again) hideLines();  // the same word again: the lines stay, and a bubble open with them
  await ordered;
  shownOrder = orderKey();
  shownResources = installedKey();

  let info;
  try {
    info = await lookup("resolve", { w: typed });
  } catch (err) {
    if (token !== state.token) return;
    noCurrent();
    hideLines();
    if (err.status === 503) {  // Lexique: Définition offers it, the others wait for it
      for (const p of panels) {
        if (p === def) showMissing(p, [BASE]); else showMsg(p, `Installez d'abord ${nameOf(BASE)}.`);
      }
    } else {
      for (const p of panels) showMsg(p, err.message, true);
    }
    return;
  }
  if (token !== state.token) return;
  if (!info.known) {
    hideLines();
    stopSearch(typed, info.close);
    return;
  }
  const word = info.entry;
  state.word = word;
  if (showAdvice(info, typed)) homoNote.hidden = true;  // the participle line names the verbs
  else showHomonyms(info, word);
  if (word !== counted) {
    counted = word;
    addHistory(word, info.verb);  // and one more in the counts, in the same request
  }
  const query = { word, typed, info };
  let conjLoad = null;
  let synLoad = null;
  for (const p of panels) {
    if (p === conj && !info.verb) {  // "été", "fermée": the line above Définition offers the verb
      skipPanel(p, word, `« ${word} » n'est pas un verbe.`);
      continue;
    }
    if (cannotAsk(p)) continue;
    if (p === ex) startExamples(ex, query, token, conjLoad);  // after Conjugaison, placed before it
    else if (p === usage) startUsage(usage, query, token, synLoad);  // after Synonymes, likewise
    else if (p === conj) conjLoad = loadPanel(p, query, token);
    else if (p === syn) synLoad = loadPanel(p, query, token);
    else loadPanel(p, query, token);
  }
  if (word !== typed) addNote(def, `${typed} → ${word}`);  // after the load emptied the header
}

// A resource installed or removed: the panels of the word shown take it into account, and the home page's card
// says what is under way.
onResources(s => {
  setHomeTop(homeCard(s));
  if (state.word && shownResources !== null && installedKey() !== shownResources) search(wordFromHash(), true);
});

setupHome();
setupHistory();
setupAdvice();
setupResources();
setupCredits();
setupSettings(applyOrder);
setupSuggest();
setupProgress(() => openManager());
onSearch(search);
document.getElementById("search").addEventListener("submit", e => { e.preventDefault(); go(input.value); });
window.addEventListener("hashchange", route);
document.addEventListener("keydown", typeToSearch);
route();
