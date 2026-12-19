// Google Books Ngram (resource "ngram"), in Usage: the word against its closest synonyms (query.synonyms, from the
// source shown in Synonymes: usage.js), 1800 to 2019, per million words, smoothed. The legend's synonyms search
// their word; the searched word's series is thick and named on the plot (chart/draw.js).
import { lookup } from "../api.js";
import { drawChart } from "../chart/draw.js";
import { go } from "../nav.js";
import { button, el } from "../util/ui.js";

const COLORS = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)", "var(--s6)"];
const RECENT_YEARS = 20;

// The searched word first, then its synonyms from the most used to the least over the last RECENT_YEARS years;
// those without data last. The colours follow that order.
function byUse(list) {
  const use = v => v ? v.slice(-RECENT_YEARS).reduce((sum, x) => sum + x, 0) : -1;
  const [main, ...syns] = list.map((s, i) => ({ name: s.word, values: s.values, main: i === 0 }));
  syns.sort((a, b) => use(b.values) - use(a.values));
  return [main, ...syns].map((s, i) => ({ ...s, color: COLORS[i] }));
}

function legend(series) {
  const box = el("div", "legend");
  box.append(...series.map(s => {
    const k = s.main ? el("span", "key main") : button("key", "", () => go(s.name));
    if (!s.main) k.title = `Chercher « ${s.name} »`;
    const swatch = el("i");
    swatch.style.background = s.color;
    k.append(swatch, s.name);
    if (s.values === null) k.append(el("span", "none", "(aucune donnée)"));
    return k;
  }));
  return box;
}

export const NGRAM_USAGE = {
  name: "Google Books Ngram",
  resource: "ngram",
  load: query => lookup("usage", { w: query.word, s: (query.synonyms || []).join("|") }),
  render(data, query) {
    const series = byUse(data.series);
    const root = el("div", "usage");
    const plot = el("div", "plot");
    const tip = el("div", "chart-tip");
    tip.hidden = true;
    const box = el("div", "usage-plot");
    box.append(plot, tip);
    root.append(legend(series), box);
    if (!query.synonyms?.length) root.append(el("p", "usage-note", "Sans synonyme : installez une source de Synonymes pour comparer."));
    const c = { plot, tip, data: { series, start: data.start, smoothing: data.smoothing } };
    new ResizeObserver(() => drawChart(c)).observe(plot);
    return root;
  },
};
