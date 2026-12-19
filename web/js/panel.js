// One panel (Définition, Synonymes, Conjugaison…): a header with its title and the source shown, a body the
// page draws itself from the server's answers (no frame, nothing from elsewhere), and a footer that credits the
// source and its licence. A panel whose resources are not installed names them, with a button that opens the
// resource manager on them.
import { isAvailable, isInstalled, nameOf, resourceOf } from "./progress.js";
import { openManager } from "./resources.js";
import { state } from "./state.js";
import { hideToc, renderToc } from "./toc.js";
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
  const next = button("next-source", "");
  next.hidden = true;
  head.append(title, site, note, next, open);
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
  const p = {
    spec, el: root, head, site, note, open, next, toc, body, msg, content, foot,
    collapsed: false,
    loadId: 0,  // the latest load; an older one that finishes late is dropped
    query: null,  // what the panel shows: { word, typed, info } (sources/README.md)
    asked: [],  // the sources it can ask for it: used and installed, by preference
    source: null,  // the one shown
    data: null,  // what it answered
    tocSection: "",  // the shortcuts' section shown (a voice in Conjugaison), and the shortcut last clicked
    tocFocus: null,
    tocSections: null,
    onPick: null,  // told of each shortcut clicked (toc.js)
    onShow: null,  // called with { source, data } once a source has the word (the next search starts afresh)
  };
  next.addEventListener("click", () => askNext(p));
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
  offerNext(p, source);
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
  const parts = [el("span", "", source.credit || source.name)];
  if (link) {
    const page = el("a", "", "page de l'entrée");
    page.href = link;
    page.target = "_blank";
    page.rel = "noopener noreferrer";
    parts.push(" (", page, ")");
  }
  p.foot.replaceChildren(...parts, " · ", licence);
}

// The header's button, which asks the next source: only with another one to ask.
function offerNext(p, source) {
  const others = source ? p.asked.filter(s => s !== source) : [];
  p.next.hidden = !others.length;
  if (!others.length) return;
  const after = p.asked[(p.asked.indexOf(source) + 1) % p.asked.length];
  p.next.textContent = `${after.name} ›`;
  p.next.title = `Source suivante : ${after.name}`;
  p.next.setAttribute("aria-label", p.next.title);
}

// Draws what `source` has for the word, and its shortcuts if it has any (toc.js).
function show(p, source, data) {
  p.source = source;
  p.data = data;
  showCredit(p, source, source.link ? source.link(p.query, data) : "");
  showContent(p, source.render(data, p.query));
  if (data.note) addNote(p, data.note);
  if (source.toc) renderToc(p, source.toc(data)); else hideToc(p);
}

const missText = misses => misses.map(m => m.error ? `${m.source.name} : ${m.error}` : m.source.name).join(" ; ");

// Asks the panel's sources for `query` in turn, the installed ones by preference, and shows the first that has
// the word. Resolves to { source, data }, or null (nothing, or a newer search or load). `token`: the search's.
export async function loadPanel(p, query, token) {
  waitPanel(p);
  p.query = query;
  p.asked = p.spec.used.filter(s => isInstalled(s.resource));
  const id = p.loadId;
  const wanted = () => token === state.token && id === p.loadId;
  const misses = [];
  for (const source of p.asked) {
    p.site.textContent = `· ${source.name}`;
    let data = null;
    try {
      data = await source.load(query);
    } catch (err) {
      if (!wanted()) return null;
      misses.push({ source, error: err.message });
      continue;
    }
    if (!wanted()) return null;
    if (data) {
      show(p, source, data);
      return { source, data };
    }
    misses.push({ source });
  }
  showCredit(p, null);
  const failed = misses.some(m => m.error);
  showMsg(p, failed ? `Erreur : ${missText(misses)}` : `Rien pour « ${query.word} » (${missText(misses)}).`, failed);
  if (p.spec.collapsible && !failed) setCollapsed(p, true, query.word);
  return null;
}

// The header's button: the same word in the next source only, whatever it answers. A click while it loads goes on
// to the one after.
async function askNext(p) {
  if (!p.query || p.asked.length < 2) return;
  const source = p.asked[(p.asked.indexOf(p.source) + 1) % p.asked.length];
  const id = ++p.loadId;
  p.source = source;
  p.site.textContent = `· ${source.name}`;
  offerNext(p, source);
  setNote(p, "");
  showMsg(p, "Chargement…");
  let data = null;
  try {
    data = await source.load(p.query);
  } catch (err) {
    if (id === p.loadId) showMsg(p, `${source.name} : ${err.message}`, true);
    return;
  }
  if (id !== p.loadId) return;
  if (!data) {
    showMsg(p, `${source.name} n'a rien pour « ${p.query.word} ».`);
    return;
  }
  show(p, source, data);
  if (p.onShow) p.onShow({ source, data });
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

// None of the resources `ids` is installed: says which, with a button that opens the manager on those this version
// can install. The others are to come.
export function showMissing(p, ids) {
  p.loadId++;
  showCredit(p, null);
  const names = ids.map(nameOf);
  const ready = ids.filter(isAvailable);
  if (!ready.length) {
    showMsg(p, `${p.spec.title} arrive bientôt : ${names.join(", ")} ne s'installe pas encore dans cette version.`);
    return;
  }
  const text = ids.length > 1
    ? `${p.spec.title} a besoin de ${names.slice(0, -1).join(", ")} ou ${names[names.length - 1]} : aucune n'est installée.`
    : `${p.spec.title} a besoin de ${names[0]}, qui n'est pas installée.`;
  const install = button("panel-install", ready.length > 1 ? "Voir ces ressources" : `Installer ${nameOf(ready[0])}`,
    () => openManager({ select: ready }));
  showMsg(p, text, false, install);
}
