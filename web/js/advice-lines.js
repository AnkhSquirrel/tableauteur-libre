// The lines above Définition on the word searched, each with a "?" badge whose bubble (tip.js) is drawn by
// advice-body.js, as in the répertoire de conseils (advice.js):
// - in the accent colour, a caution: the words it is often taken for (confusions.js), a criticised use of it;
// - in red, a fault of style: a present participle, an adverb in "-ment", a poor word (poor.js), with the ways to
//   do without them (rewrites.js).
// Everything is in the page: Lexique's answer (GET /api/resolve) says what the word is.
import { paronymBody, poorBars, rewriteBody } from "./advice-body.js";
import { misuseOf, paronymsOf } from "./confusions.js";
import { go } from "./nav.js";
import { poorLabel, poorOf, poorTip } from "./poor.js";
import { ADVERB, PARTICIPLE, rewritesOf } from "./rewrites.js";
import { hideTip, makeTip } from "./tip.js";
import { button, el } from "./util/ui.js";

// A line, hidden at first, and its badge and bubble. `kind`: "confuse" (accent) or "poor" (red), for the line,
// the badge and the bubble's colour (css/panel.css); `label`: what the bubble tells, for screen readers.
function line(kind, label) {
  const note = el("div", `${kind}-note`);
  note.setAttribute("role", "status");
  note.hidden = true;
  const help = makeTip(`${kind}-info`, label);
  help.tip.dataset.kind = kind;
  return { note, help };
}

const paronyms = line("confuse", "Le sens de chaque mot");
const misuse = line("confuse", "Ce qu'on écrit à la place");
const participle = line("poor", "Comment remplacer ce participe présent");
const adverb = line("poor", "Comment remplacer cet adverbe");
const poor = line("poor", "Comment remplacer ce mot");
const LINES = [paronyms, misuse, participle, adverb, poor];

// The lines, in their order, for the column above Définition (app.js).
export const adviceLines = LINES.map(l => l.note);

let about = null;  // what the lines say, to leave them (and a bubble open) alone when a search says the same

export function hideAdvice() {
  about = null;
  for (const l of LINES) {
    hideTip(l.help);
    l.note.hidden = true;
  }
}

const title = text => el("div", "tip-title", text);

// Shows the lines on the word searched: `typed`, as typed; `info`, resolve's answer. Returns whether the
// participle line is shown, which says what the line on the verbs would (app.js then hides that one).
export function showAdvice(info, typed) {
  const words = [typed, info.entry, info.lemma].filter(Boolean);
  const par = words.map(paronymsOf).find(Boolean) || null;
  const mis = words.map(misuseOf).find(Boolean) || null;
  // "souriant": the participle of "sourire" first of all; "étudiant", a noun, gets the line on its verb instead.
  const verbs = info.participle ? info.verbs : [];
  const isAdverb = Boolean(info.adverb);
  const weak = poorOf(info.entry);
  const now = JSON.stringify([par && par.word[0], mis && mis.expr, typed, verbs, isAdverb, weak && weak.word]);
  if (now === about) return verbs.length > 0;
  hideAdvice();
  about = now;

  if (par) {
    paronyms.help.tip.replaceChildren(title("Ne pas confondre"), ...paronymBody(par));
    paronyms.note.replaceChildren(el("span", "", "Ne pas confondre avec"),
      ...par.others.map(([w]) => button("confuse-word", w, () => go(w))), paronyms.help.badge);
    paronyms.note.hidden = false;
  }
  if (mis) {
    misuse.help.tip.replaceChildren(title(`Remplacer « ${mis.expr} »`), ...rewriteBody(mis));
    misuse.note.replaceChildren(el("span", "", `Emploi critiqué : « ${mis.expr} »${mis.sense ? ` ${mis.sense}` : ""}`),
      misuse.help.badge);
    misuse.note.hidden = false;
  }
  if (verbs.length) {
    participle.help.tip.replaceChildren(title(`Remplacer « ${typed} »`), ...rewriteBody(PARTICIPLE));
    participle.note.replaceChildren(el("span", "", `Participe présent ${verbs.length > 1 ? "des verbes" : "du verbe"}`),
      ...verbs.map(v => button("homo-verb", v, () => go(v))), participle.help.badge);
    participle.note.hidden = false;
  }
  if (isAdverb) {
    adverb.help.tip.replaceChildren(title(`Remplacer « ${info.entry} »`), ...rewriteBody(ADVERB));
    adverb.note.replaceChildren(el("span", "", "Adverbe en « -ment »"), adverb.help.badge);
    adverb.note.hidden = false;
  }
  if (weak) {
    poor.note.dataset.poor = weak.level;
    const parts = [el("span", "", poorLabel(weak)), poorBars(weak)];
    for (const part of parts) part.title = poorTip(weak);  // not on the badge, which has its bubble
    const rewrites = rewritesOf(weak.word);
    if (rewrites) {
      poor.help.tip.replaceChildren(title(`Remplacer « ${weak.word} »`), ...rewriteBody(rewrites));
      parts.push(poor.help.badge);
    }
    poor.note.replaceChildren(...parts);
    poor.note.hidden = false;
  }
  return verbs.length > 0;
}
