// One panel (Définition, Synonymes, Conjugaison…): a header with its title and the source shown, a body the
// page draws itself from the server's answers (no frame, nothing from elsewhere), and a footer that credits the
// source and its licence. A panel whose resources are not installed names them, with a button that opens the
// resource manager on them.
import { nameOf, resourceOf } from "./progress.js";
import { openManager } from "./resources.js";
import { button, el } from "./util/ui.js";

export function makePanel(spec) {
  const root = el("section", "panel");
  root.dataset.id = spec.id;
  root.setAttribute("aria-label", spec.title);
  const head = el("div", "panel-head");
  const title = el("h2", "panel-title", spec.title);
  const site = el("span", "panel-site");
  const note = el("span", "panel-note");
  const open = el("a", "open", "↗");
  open.target = "_blank";
  open.rel = "noopener noreferrer";
  open.hidden = true;
  head.append(title, site, note, open);
  const toc = el("nav", "panel-toc");
  toc.hidden = true;
  toc.setAttribute("aria-label", "Raccourcis");
  const body = el("div", "panel-body");
  const msg = el("div", "panel-msg", "Tapez un mot ci-dessus.");
  const content = el("div", "panel-content");
  content.hidden = true;
  body.append(msg, content);
  const foot = el("footer", "panel-foot");
  foot.hidden = true;
  root.append(head, toc, body, foot);
  const p = { spec, el: root, head, site, note, open, toc, body, msg, content, foot, collapsed: false, loadId: 0 };
  if (spec.collapsible) {
    const strip = button("strip", "", () => setCollapsed(p, false));
    strip.title = "Déplier";
    root.append(strip);
  }
  return p;
}

// What the header notes; whole in the tooltip, as it may be cut short.
export function setNote(p, text) { p.note.textContent = p.note.title = text; }

// Puts `text` before what the header already notes.
export function addNote(p, text) { setNote(p, [text, p.note.textContent].filter(Boolean).join(" · ")); }

// The source shown, in the header and the footer: its name, its resource's licence (with a link), and ↗ to the
// entry on the source's own site, if it has one (`link`). Nothing for null.
export function showCredit(p, source, link = "") {
  p.site.textContent = source ? `· ${source.name}` : "";
  p.open.hidden = !link;
  if (link) {
    p.open.href = link;
    p.open.title = `Ouvrir sur le site : ${source.name}`;
  } else {
    p.open.removeAttribute("href");
  }
  const res = source && resourceOf(source.resource);
  p.foot.hidden = !res;
  if (!res) return;
  const licence = el("a", "", res.licence.name);
  licence.href = res.licence.url;
  licence.target = "_blank";
  licence.rel = "noopener noreferrer";
  licence.title = res.licence.summary;
  p.foot.replaceChildren(el("span", "", `${source.credit || source.name} · `), licence);
}

// Folds a panel into a strip; the other columns share the freed width.
export function setCollapsed(p, on, word = "") {
  p.collapsed = on;
  p.el.classList.toggle("collapsed", on);
  if (on) p.el.querySelector(".strip").replaceChildren(el("b", "", p.spec.title), ` · rien pour « ${word} »`);
}

// A message in place of the content; `extra`: elements after the text (buttons).
export function showMsg(p, text, isError = false, ...extra) {
  p.msg.replaceChildren(el("p", "", text), ...extra);
  p.msg.classList.toggle("err", isError);
  p.msg.hidden = false;
  p.content.hidden = true;
  p.content.replaceChildren();
  p.toc.hidden = true;
}

// Draws `node` in the body, scrolled to the top.
export function showContent(p, node) {
  p.content.replaceChildren(node);
  p.content.hidden = false;
  p.msg.hidden = true;
  p.body.scrollTop = 0;
}

// Empties the panel until the answer for `word` comes.
export function waitPanel(p) {
  p.loadId++;
  if (p.collapsed) setCollapsed(p, false);  // every search starts unfolded
  setNote(p, "");
  showMsg(p, "Chargement…");
}

// Back to the page before any search (app.js, goHome). A load under way is dropped.
export function resetPanel(p) {
  p.loadId++;
  if (p.collapsed) setCollapsed(p, false);
  setNote(p, "");
  showCredit(p, null);
  showMsg(p, "Tapez un mot ci-dessus.");
}

// Instead of a load, for a word not worth asking about (`text`: why): folds the panel if it can be.
export function skipPanel(p, word, text) {
  p.loadId++;
  showCredit(p, null);
  showMsg(p, text);
  if (p.spec.collapsible) setCollapsed(p, true, word);
}

// None of the resources `ids` is installed: says which, with a button that opens the manager on them.
export function showMissing(p, ids) {
  p.loadId++;
  showCredit(p, null);
  const names = ids.map(nameOf);
  const text = ids.length > 1
    ? `${p.spec.title} a besoin de ${names.slice(0, -1).join(", ")} ou ${names[names.length - 1]} : aucune n'est installée.`
    : `${p.spec.title} a besoin de ${names[0]}, qui n'est pas installée.`;
  const install = button("panel-install", ids.length > 1 ? "Voir ces ressources" : `Installer ${names[0]}`,
    () => openManager({ select: ids }));
  showMsg(p, text, false, install);
}
