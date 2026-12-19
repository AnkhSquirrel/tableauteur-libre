// The text of a piece of advice, drawn the same in the "?" bubbles (advice-lines.js, tense-tip.js) and in the
// répertoire de conseils (advice.js). Each function returns the elements of the body, without the title, which
// the caller adds. The styles (tip-*) are in css/panel.css; their colour is --c.
import { poorLevel } from "./poor.js";
import { el } from "./util/ui.js";

// The ways to do without a word (rewrites.js), or to write in place of a criticised use (confusions.js):
// { sum, ways: [[way, before, after, author?], ...], keep } or, in place of `keep`, `note`.
export function rewriteBody({ sum, ways, keep, note = `À garder : ${keep}` }) {
  const list = el("ul", "tip-uses");
  for (const [way, before, after, author] of ways) {
    const li = el("li");
    li.append(el("span", "tip-way", author ? `${way} (${author})` : way),
      el("span", "tip-before", before), el("span", "tip-after", `→ ${after}`));
    list.append(li);
  }
  return [el("p", "tip-sum", sum), list, el("p", "tip-note", note)];
}

// Words often taken one for another, as paronymsOf answers (confusions.js): each with its meaning and an example.
export function paronymBody({ word, others, hint }) {
  const list = el("ul", "tip-uses");
  for (const [w, meaning, example] of [word, ...others]) {
    const li = el("li");
    li.append(el("span", "tip-way", w), ` : ${meaning}`, el("span", "tip-ex", example));
    list.append(li);
  }
  return hint ? [list, el("p", "tip-note", hint)] : [list];
}

// The uses of a tense, as usageOf answers (tenses.js).
export function tenseBody({ sum, uses, note }) {
  const list = el("ul", "tip-uses");
  for (const [use, example] of uses) {
    const li = el("li");
    li.append(el("span", "tip-use", use), el("span", "tip-ex", `« ${example} »`));
    list.append(li);
  }
  return [el("p", "tip-sum", sum), list, ...(note ? [el("p", "tip-note", note)] : [])];
}

// The level of a poor word (poor.js), as three rising bars, the lowest first: all lit for level 1, only the
// lowest for level 3.
export function poorBars(poor) {
  const bars = el("span", "poor-bars");
  bars.setAttribute("role", "img");
  bars.setAttribute("aria-label", poorLevel(poor));
  for (let i = 1; i <= 3; i++) bars.append(el("span", i <= 4 - poor.level ? "on" : ""));
  return bars;
}
