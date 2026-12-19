// Draws the usage chart as SVG: axes, one line per word, and a hover tooltip. The searched word (`main`) stands out:
// thick line, on top, with its name. Each series' colour is a theme variable (`color`: "var(--s1)"…), set as a
// style, so every theme can change it.
import { el } from "../util/ui.js";

function niceTicks(max, count = 4) {
  if (!(max > 0)) return [0, 1];
  const raw = max / count, mag = 10 ** Math.floor(Math.log10(raw)), f = raw / mag;
  const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * mag;
  const ticks = [];
  for (let i = 0; ; i++) {
    const v = +(i * step).toPrecision(12);
    ticks.push(v);
    if (v >= max) break;
  }
  return ticks;
}

function stepDigits(step) {
  const lead = +(step / 10 ** Math.floor(Math.log10(step))).toFixed(3);
  return Math.max(0, Math.ceil(-Math.log10(step) - 1e-9) + (lead === 2.5 ? 1 : 0));
}

const SVG_NS = "http://www.w3.org/2000/svg";
function svgEl(name, attrs, text) {
  const e = document.createElementNS(SVG_NS, name);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  return e;
}

// Writes a word's name at the right end of its line: above it, or below when
// there is no room. yAt(i) is the line's height at point i (n points, `step`
// apart). The SVG must already be in the page: the text is measured.
function nameLine(svg, name, { right, top, bottom, step, n, yAt }) {
  const label = svgEl("text", { class: "name", x: right, "text-anchor": "end" }, name);
  svg.append(label);
  const ys = [];
  for (let i = Math.max(0, n - 1 - Math.ceil(label.getComputedTextLength() / step)); i < n; i++) ys.push(yAt(i));
  const above = Math.min(...ys) - 7;
  label.setAttribute("y", above - 10 >= top ? above : Math.min(Math.max(...ys) + 17, bottom - 4));
}

const perMillion = v => (v || 0) * 1e6;  // share of all words -> per million words
const formatValue = v => v.toLocaleString("fr-FR", { maximumSignificantDigits: 3 });

// What every part of the drawing shares: the words that have values, the number
// of years `n`, the plot's box in the SVG, and the scales x(year index) and
// y(value per million).
function layout({ series, start, smoothing }, width, height) {
  const shown = series.filter(s => s.values);
  // Years past the end of the corpus come back as 0 for every series: drop them.
  let n = Math.max(...shown.map(s => s.values.length));
  while (n > 2 && shown.every(s => !s.values[n - 1])) n--;

  const ticks = niceTicks(Math.max(...shown.flatMap(s => s.values.slice(0, n).map(perMillion))));
  const digits = stepDigits(ticks[1] - ticks[0]);
  const tickLabels = ticks.map(v =>
    v.toLocaleString("fr-FR", { minimumFractionDigits: digits, maximumFractionDigits: digits }));

  const left = 12 + Math.max(...tickLabels.map(s => s.length)) * 6.3, right = width - 14;
  const top = 20, bottom = height - 22;
  const max = ticks[ticks.length - 1];
  return {
    shown, start, smoothing, n, ticks, tickLabels, width, height, left, right, top, bottom,
    x: i => left + (i / (n - 1)) * (right - left),
    y: v => bottom - (v / max) * (bottom - top),
  };
}

function drawAxes(svg, { start, smoothing, n, ticks, tickLabels, height, left, right, x, y }) {
  ticks.forEach((v, i) => {
    const line = Math.round(y(v)) + 0.5;
    svg.append(svgEl("line", { class: "grid", x1: left, x2: right, y1: line, y2: line }));
    svg.append(svgEl("text", { x: left - 6, y: y(v) + 4, "text-anchor": "end" }, tickLabels[i]));
  });
  const span = n - 1;
  const step = [10, 20, 25, 50, 100].find(s => span / s <= (right - left) / 56) || 100;
  for (let year = Math.ceil(start / step) * step; year <= start + span; year += step)
    svg.append(svgEl("text", { x: x(year - start), y: height - 6, "text-anchor": "middle" }, String(year)));
  svg.append(svgEl("text", { x: right, y: 12, "text-anchor": "end" },
    `par million de mots · lissage ±${smoothing} ans`));
}

function drawLines(svg, { shown, n, x, y }) {
  for (const s of [...shown].reverse()) {  // the searched word comes first: drawn last, it is on top
    const d = s.values.slice(0, n)
      .map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(perMillion(v)).toFixed(1)}`).join("");
    if (s.main) svg.append(svgEl("path", { class: "line halo", d }));
    const line = svgEl("path", { class: s.main ? "line main" : "line", d });
    line.style.stroke = s.color;
    svg.append(line);
  }
}

// Hover: crosshair, dots and a tooltip (`tip`) for the nearest year.
function addHover(svg, tip, { shown, start, n, width, height, left, right, top, bottom, x, y }) {
  const cross = svgEl("line", { class: "cross", y1: top, y2: bottom, visibility: "hidden" });
  const dots = shown.map(s => {
    const dot = svgEl("circle", { class: "dot", r: s.main ? 5 : 4, visibility: "hidden" });
    dot.style.fill = s.color;
    return dot;
  });
  const hit = svgEl("rect", { x: left, y: 0, width: right - left, height, fill: "transparent" });
  svg.append(cross, ...[...dots].reverse(), hit);

  hit.addEventListener("pointerleave", () => {
    for (const mark of [cross, ...dots]) mark.setAttribute("visibility", "hidden");
    tip.hidden = true;
  });
  hit.addEventListener("pointermove", e => {
    const pointer = e.clientX - svg.getBoundingClientRect().left;
    const i = Math.max(0, Math.min(n - 1, Math.round(((pointer - left) / (right - left)) * (n - 1))));
    const at = x(i);
    cross.setAttribute("x1", at);
    cross.setAttribute("x2", at);
    shown.forEach((s, k) => {
      dots[k].setAttribute("cx", at);
      dots[k].setAttribute("cy", y(perMillion(s.values[i])));
    });
    for (const mark of [cross, ...dots]) mark.setAttribute("visibility", "visible");

    tip.replaceChildren(el("div", "yr", String(start + i)), ...shown.map(s => {
      const row = el("div", s.main ? "row main" : "row");
      const swatch = el("i");
      swatch.style.background = s.color;
      row.append(swatch, s.name, el("span", "v", formatValue(perMillion(s.values[i]))));
      return row;
    }));
    tip.hidden = false;
    const tipWidth = tip.offsetWidth;
    tip.style.left = `${at + 12 + tipWidth > width ? at - 12 - tipWidth : at + 12}px`;
    tip.style.top = `${Math.max(0, Math.min(top, height - tip.offsetHeight))}px`;  // six words fill a short plot
  });
}

// `c`: { plot, tip, data: { series: [{ name, values, main, color }], start, smoothing } }.
export function drawChart(c) {
  const width = c.plot.clientWidth, height = c.plot.clientHeight;
  if (width < 80 || height < 60) return;
  const box = layout(c.data, width, height);
  const { shown, start, n, right, top, bottom, x, y } = box;

  const svg = svgEl("svg", { width, height, viewBox: `0 0 ${width} ${height}`, role: "img",
    "aria-label": `Fréquence de ${shown.map(s => s.name).join(", ")} dans Google Books Ngram, ${start}–${start + n - 1}` });
  drawAxes(svg, box);
  drawLines(svg, box);
  addHover(svg, c.tip, box);
  c.plot.replaceChildren(svg);

  const main = shown.find(s => s.main);
  if (main) nameLine(svg, main.name, { right, top, bottom, step: x(1) - x(0), n,
    yAt: i => y(perMillion(main.values[i])) });
}
