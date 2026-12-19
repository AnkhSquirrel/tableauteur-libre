// Shortcuts zone at the top of a panel (the tenses in Conjugaison): buttons that scroll the panel's body to a part
// of what it shows. Filled from the source's optional toc(data):
//   [{ title, rows: [{ id, label, lines: [[{ id, label }], …] }] }]
// one section per voice, one row per mood, one line of simple tenses then one of compound tenses. `id` names the
// element of the content it scrolls to (data-toc). The panel opens on the tense last clicked (p.tocFocus), else on
// its spec.focus; p.onPick, if set, is told of each click. The current tense has a "?" badge with its uses
// (tense-tip.js).
import { hideTenseTip, showTenseBadge } from "./tense-tip.js";
import { button, el, segmented } from "./util/ui.js";

export function hideToc(p) {
  hideTenseTip(p);
  p.toc.hidden = true;
  p.toc.replaceChildren();
  p.tocSections = null;
}

// The shortcut to open on, in the current section: { row, item }, or null.
function focusItem(p, section) {
  const items = section.rows.flatMap(row => row.lines.flat().map(item => ({ row, item })));
  const wanted = p.tocFocus || p.spec.focus;
  return (wanted && items.find(({ row, item }) => row.id === wanted.mood && item.id.endsWith(`/${wanted.tense}`)))
    || null;
}

// Draws the shortcuts once the content is shown, and scrolls to the tense to open on.
export function renderToc(p, sections) {
  if (!sections || !sections.length) { hideToc(p); return; }
  p.tocSections = sections;
  if (!sections.some(s => s.title === p.tocSection)) p.tocSection = sections[0].title;
  draw(p);
  p.toc.hidden = false;
  const section = sections.find(s => s.title === p.tocSection);
  const found = focusItem(p, section);
  if (found) jump(p, found.row, found.item, false);
}

// One block per mood: its name, then its tenses in a grid where line 2 (compound tenses) is aligned under line 1
// (simple tenses). The voice switch sits at the right of the first block's name.
function draw(p) {
  hideTenseTip(p);
  const sections = p.tocSections;
  const voices = sections.length > 1 &&
    segmented("Voix", sections.map(s => ({ key: s.title, text: s.title })), p.tocSection, title => {
      p.tocSection = title;
      draw(p);
      const section = sections.find(s => s.title === title);
      const found = focusItem(p, section);
      if (found) jump(p, found.row, found.item, false);
      else jumpTo(p, section.rows[0]?.lines[0]?.[0]?.id);
    });
  const current = sections.find(s => s.title === p.tocSection);
  const blocks = current.rows.map((row, i) => {
    const block = el("div", "toc-block");
    block.dataset.mood = row.id;
    const head = el("div", "toc-head");
    head.append(el("span", "toc-mode", row.label));
    if (i === 0 && voices) head.append(voices);
    const grid = el("div", "toc-grid");
    const n = Math.max(...row.lines.map(l => l.length));
    grid.style.setProperty("--n", n);
    row.lines.forEach((line, li) => {
      for (const item of line) {
        const cell = el("span", "toc-cell");
        const b = button(li > 0 ? "tense compound" : "tense", item.label, () => jump(p, row, item));
        b.title = `${row.label} : ${item.label.toLowerCase()}`;
        b.dataset.target = item.id;
        cell.append(b);
        grid.append(cell);
      }
      for (let k = line.length; k < n; k++) grid.append(el("span"));
    });
    block.append(head, grid);
    return block;
  });
  p.toc.replaceChildren(...blocks);
}

// Scrolls the body only (scrollIntoView would also scroll the page around it, on narrow screens where the panels
// are stacked). Returns the element, or null.
function jumpTo(p, id) {
  const target = id && [...p.content.querySelectorAll("[data-toc]")].find(e => e.dataset.toc === id);
  if (!target) return null;
  p.body.scrollTop += target.getBoundingClientRect().top - p.body.getBoundingClientRect().top;
  return target;
}

// `byUser`: a click, remembered as the tense to open on and passed to p.onPick.
function jump(p, row, item, byUser = true) {
  const target = jumpTo(p, item.id);
  if (!target) return;
  p.toc.querySelectorAll("[aria-current]").forEach(b => b.removeAttribute("aria-current"));
  const b = [...p.toc.querySelectorAll(".tense")].find(x => x.dataset.target === item.id);
  const tense = item.id.split("/").pop();
  if (b) {
    b.setAttribute("aria-current", "true");
    showTenseBadge(p, b, row.id, tense);
  }
  p.content.querySelectorAll(".current").forEach(e => e.classList.remove("current"));
  target.classList.add("current");
  const section = p.tocSections?.find(s => s.title === p.tocSection);
  const voice = section?.voice || p.tocSection;
  if (!byUser) {
    if (p.onPick) p.onPick({ voice, mood: row.id, tense, item, initial: true });
    return;
  }
  target.classList.remove("flash");
  void target.offsetWidth;  // restarts the animation
  target.classList.add("flash");
  p.tocFocus = { mood: row.id, tense };
  if (p.onPick) p.onPick({ voice, mood: row.id, tense, item, initial: false });
}
