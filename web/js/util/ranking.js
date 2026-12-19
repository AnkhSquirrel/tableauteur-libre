// The rankings drawn with bars (Synonymes' closest words, Autour du mot's associated words): each word a button
// that searches it, a bar scaled to the first, and a number. `rows`: [{ word, score }], the first the highest.
// `number(row)`: the text at the end of the line (the score by default); `tip(row)`: the line's title.
import { go } from "../nav.js";
import { button, el } from "./ui.js";

export function rankingList(rows, { number = r => String(r.score), tip = null } = {}) {
  const max = Math.max(...rows.map(r => r.score), 0) || 1;
  const list = el("ol", "rank-list");
  for (const r of rows) {
    const li = el("li");
    const bar = el("span", "rank-bar");
    const fill = el("span");
    fill.style.setProperty("--w", `${Math.round((r.score / max) * 100)}%`);
    bar.append(fill);
    li.append(button("syn-word", r.word, () => go(r.word)), bar, el("span", "rank-score", number(r)));
    if (tip) li.title = tip(r);
    list.append(li);
  }
  return list;
}
