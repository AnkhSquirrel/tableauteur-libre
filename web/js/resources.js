// The resource manager window (Paramètres → Ressources, the home page's card, a panel's "Installer"): the
// resources by category, with their options and sizes; the jobs and their progress; then a confirmation with the
// licences, the sizes and the free space. Lexique, which every other resource needs, stays ticked.
import { cancelAll, estimate, install, removeResource, resourceAction } from "./api.js";
import { bar, onResources, refreshResources, resources, takeSnapshot } from "./progress.js";
import { formatSize } from "./util/text.js";
import { button, el } from "./util/ui.js";

const RUNNING = ["downloading", "building"];
const STATUS = {
  queued: "En attente",
  downloading: "Téléchargement",
  building: "Construction",
  error: "Erreur",
  cancelled: "Annulée",
  interrupted: "Interrompue",
};

let box = null;
let view = "list";  // or "confirm"
let selected = new Set();  // ids ticked, to install
const chosen = {};  // id -> { option: value }, as the page shows them
let plan = null;  // the server's estimate for the selection: { ids, download, built, disk, free, enough }
let planAsked = 0;
let message = "";
let shape = "";  // a key of what the list shows, progress aside: a new key redraws it all, else only the states
const openGroups = new Set();  // the categories unfolded (keys of panels), kept from one drawing to the next
const openItems = new Set();  // the resources whose description is unfolded

const link = (text, href, title = "") => {
  const a = el("a", "", text);
  a.href = href;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  if (title) a.title = title;
  return a;
};
const byId = id => resources().resources.find(r => r.id === id);
const groupOf = id => byId(id)?.panels[0];
const busyJob = r => r.job && (r.job.status === "queued" || RUNNING.includes(r.job.status));
const indispensable = r => !r.depends.length;  // Lexique: always ticked, until installed

// The options of `r` as chosen in the window: those installed, else the defaults, with the user's changes.
function optionsOf(r) {
  const base = r.installed ? r.installed.options : Object.fromEntries(r.options.map(o => [o.name, o.default]));
  return { ...base, ...(chosen[r.id] || {}) };
}

// Whether `r`, installed, is to be built again with other options.
const optionsChanged = r => r.installed && r.options.some(o => String(optionsOf(r)[o.name]) !== String(r.installed.options[o.name]));

// The ids to install: those ticked, the indispensable, and their dependencies, unless installed.
function selection() {
  const ids = new Set();
  for (const id of [...resources().resources.filter(indispensable).map(r => r.id), ...selected]) {
    const r = byId(id);
    if (!r || !r.available || busyJob(r)) continue;
    if (r.installed && !optionsChanged(r)) continue;
    ids.add(id);
    for (const dep of r.depends) if (!byId(dep)?.installed) ids.add(dep);
  }
  return resources().resources.map(r => r.id).filter(id => ids.has(id));
}

const optionQuery = ids => Object.fromEntries(ids.filter(id => byId(id).options.length).map(id => [id, optionsOf(byId(id))]));

async function askPlan() {
  const ids = selection();
  const n = ++planAsked;
  if (!ids.length) {
    plan = null;
    drawFoot();
    return;
  }
  try {
    const answer = await estimate(ids, optionQuery(ids));
    if (n === planAsked) plan = answer;
  } catch (err) {
    if (n === planAsked) plan = { error: err.message };
  }
  if (n === planAsked) drawFoot();
}

// The list.

function badge(text, cls = "") {
  return el("span", `rm-badge ${cls}`.trim(), text);
}

function optionControls(r) {
  const opts = optionsOf(r);
  const wrap = el("div", "rm-options");
  for (const o of r.options) {
    const label = el("label", "rm-option");
    label.append(el("span", "", o.label));
    let input;
    if (o.choices.length) {
      input = el("select");
      for (const c of o.choices) {
        const option = el("option", "", c.label);
        option.value = c.value;
        option.selected = String(opts[o.name]) === c.value;
        input.append(option);
      }
    } else {
      input = el("input");
      input.type = "number";
      input.min = String(o.minimum);
      input.step = "1";
      // 0 means no limit: an empty field that says so, rather than a 0 to decipher.
      input.value = o.unlimited && !Number(opts[o.name]) ? "" : String(opts[o.name]);
      if (o.unlimited) input.placeholder = o.unlimited;
    }
    input.disabled = busyJob(r);
    input.addEventListener("change", () => {
      const value = o.choices.length ? input.value : Math.max(o.minimum, parseInt(input.value, 10) || 0);
      chosen[r.id] = { ...(chosen[r.id] || {}), [o.name]: value };
      if (!r.installed || optionsChanged(r)) selected.add(r.id);
      drawList();
      askPlan();
    });
    label.append(input);
    if (o.unit) label.append(el("span", "", o.unit));
    wrap.append(label);
  }
  return wrap;
}

function action(text, act, cls = "") {
  return button(`rm-action ${cls}`.trim(), text, async () => {
    try {
      await act();
    } catch (err) {
      message = err.message;
    }
    drawList();
  });
}

const act = (id, name) => async () => {
  const answer = await resourceAction(id, name);
  if (answer.check) message = `${byId(id).name} : ${answer.check.message}`;
  takeSnapshot(answer);
};

async function remove(r) {
  const size = r.installed ? ` (${formatSize(r.installed.size)})` : "";
  if (!confirm(`Supprimer ${r.name}${size} ? Il faudra la télécharger de nouveau pour s'en servir.`)) return;
  takeSnapshot(await removeResource(r.id));
  selected.delete(r.id);
}

// What a step has done: bytes ("12 Mo / 25,9 Mo"), or things counted ("20 000 / 142 694 lignes", "1 200 entrées").
function detailText(detail) {
  if (!detail || detail.done === undefined) return "";
  const n = x => x.toLocaleString("fr-FR");
  if (!detail.unit) return detail.total ? ` · ${formatSize(detail.done)} / ${formatSize(detail.total)}` : "";
  return ` · ${n(detail.done)}${detail.total ? ` / ${n(detail.total)}` : ""} ${detail.unit}`;
}

// The line under a resource: its job and its progress, or what is installed; with the actions that apply.
function stateLine(r) {
  const line = el("div", "rm-state");
  const job = r.job;
  if (job) {
    const parts = [el("span", `rm-status rm-${job.status}`, STATUS[job.status] || job.status)];
    if (RUNNING.includes(job.status)) {
      const detail = detailText(job.detail);
      parts.push(bar(job.fraction, `${r.name} : progression`),
        el("span", "rm-step", `${job.step || ""}${detail} · ${Math.round((job.fraction || 0) * 100)}\u202f%`));
    }
    if (job.message) parts.push(el("span", "rm-message", job.message));
    if (job.status === "queued" || RUNNING.includes(job.status)) {
      parts.push(action("Annuler", act(r.id, "cancel")));
    } else {
      parts.push(action(job.status === "error" ? "Réessayer" : "Reprendre", act(r.id, job.status === "error" ? "retry" : "resume")),
        action("Abandonner", act(r.id, "cancel")));
    }
    line.append(...parts);
    return line;
  }
  if (r.installed) {
    const date = r.installed.built ? new Date(r.installed.built).toLocaleDateString("fr-FR") : "";
    line.append(el("span", "rm-installed", `Installée${r.installed.version ? ` (${r.installed.version})` : ""} le ${date} · ${formatSize(r.installed.size)}`));
    // `outdated`: built by an older version of Tableauteur Libre, it lacks what this one shows.
    const message = r.installed.outdated ? "Une nouvelle version est disponible." : r.check?.message;
    if (message) line.append(el("span", "rm-message", message));
    line.append(action("Vérifier les mises à jour", act(r.id, "check")));
    if (r.check?.available || r.installed.outdated) line.append(action("Mettre à jour", act(r.id, "update"), "rm-primary"));
    line.append(action("Supprimer", () => remove(r), "rm-danger"));
  }
  return line;
}

// What a resource is, shown under its name once clicked (nameButton): its description, the other panels it feeds
// and its site; in the list (`full`), its licence and sizes too, which the confirmation
// gives on its own line.
function about(r, panels, full = true) {
  const detail = el("div", "rm-detail");
  const others = r.panels.slice(1).map(k => panels[k]);
  const meta = el("p", "rm-meta");
  if (full) {
    meta.append("Licence : ", link(r.licence.name, r.licence.url),
      ` · ${formatSize(r.estimate.download)} à télécharger · ${formatSize(r.estimate.built)} sur le disque · `);
  }
  if (others.length) meta.append(`Sert aussi à : ${others.join(", ")} · `);
  meta.append(link("site", r.homepage));
  detail.append(el("p", "rm-desc", r.description));
  detail.append(meta);
  return detail;
}

let details = 0;  // counter for the ids of the `about` blocks

// A resource's name, which shows or hides `detail` (about). `kept`: the set that remembers it shown, or null.
function nameButton(r, detail, kept = null) {
  detail.id = `rm-about-${++details}`;
  detail.hidden = !kept?.has(r.id);
  const b = button("rm-more", r.name, () => {
    detail.hidden = !detail.hidden;
    b.setAttribute("aria-expanded", String(!detail.hidden));
    if (kept && detail.hidden) kept.delete(r.id); else kept?.add(r.id);
  });
  b.setAttribute("aria-expanded", String(!detail.hidden));
  b.setAttribute("aria-controls", detail.id);
  b.title = "Ce qu'est cette ressource";
  return b;
}

function item(r, panels) {
  const row = el("div", "rm-item");
  row.dataset.id = r.id;
  const tick = el("input");
  tick.type = "checkbox";
  tick.setAttribute("aria-label", `Installer ${r.name}`);
  // Ticked and locked: an indispensable resource, and a dependency of one ticked (while that one is).
  const needed = !r.installed
    && (indispensable(r) || selection().some(id => id !== r.id && byId(id).depends.includes(r.id)));
  tick.checked = Boolean(r.installed) || (r.available && (selected.has(r.id) || needed)) || busyJob(r);
  tick.title = r.installed ? "Installée" : !r.available ? "Pas encore disponible dans cette version"
    : busyJob(r) ? "En cours d'installation" : "À installer";
  tick.disabled = Boolean(r.installed) || busyJob(r) || needed || !r.available;
  tick.addEventListener("change", () => {
    if (tick.checked) selected.add(r.id); else selected.delete(r.id);
    for (const id of selection()) openGroups.add(groupOf(id));  // a dependency added is seen
    drawList();
    askPlan();
  });
  const detail = about(r, panels);
  const head = el("div", "rm-head-line");
  head.append(tick, nameButton(r, detail, openItems));
  if (r.recommended) head.append(badge("recommandée"));
  if (!r.available) head.append(badge("indisponible", "rm-base"));
  if (!r.depends.length) head.append(badge("indispensable", "rm-base"));
  if (!r.installed) {
    const size = el("span", "rm-size", formatSize(r.estimate.download));
    size.title = "À télécharger";
    head.append(size);
  }
  row.append(head, detail);
  if (r.options.length) row.append(optionControls(r));
  row.append(stateLine(r));
  return row;
}

// The options chosen for `r`, as the confirmation names them ("Romans et nouvelles, Limiter à 20 livres"); none
// for a number left without limit.
const chosenText = r => r.options.map(o => {
  const value = optionsOf(r)[o.name];
  const choice = o.choices.find(c => c.value === String(value));
  if (choice) return choice.label;
  return o.unlimited && !Number(value) ? "" : `${o.label} ${value}${o.unit ? ` ${o.unit}` : ""}`;
}).filter(Boolean).join(", ");

// A resource in the confirmation: its name (which unfolds what it is), its options, its licence.
function planItem(r, panels) {
  const row = el("div", "rm-item");
  const detail = about(r, panels, false);
  const head = el("div", "rm-head-line");
  head.append(nameButton(r, detail));
  const opts = chosenText(r);
  if (opts) head.append(el("span", "rm-chosen", opts));
  const licence = el("span", "rm-licence", "Licence : ");
  licence.append(link(r.licence.name, r.licence.url));
  head.append(licence);
  row.append(head, detail);
  return row;
}

// Unfolds the category of the resource `id` and brings its line into view, the focus on its name. The body is
// scrolled by hand: scrollIntoView could scroll the page behind the window too.
function reveal(id) {
  openGroups.add(groupOf(id));
  drawList();
  const name = box.querySelector(`.rm-item[data-id="${id}"] .rm-more`);
  if (!name) return;
  const scroll = box.querySelector(".rm-body");
  scroll.scrollTop += name.closest(".rm-item").getBoundingClientRect().top - scroll.getBoundingClientRect().top - 8;
  name.focus({ preventScroll: true });
}

// Under a category's resources, those of another category that serve it too: "Aussi : Wiktionnaire (Définition)",
// each name leading to its line.
function alsoLine(list, panels) {
  const line = el("p", "rm-also", "Aussi : ");
  list.forEach((r, i) => {
    const where = panels[r.panels[0]];
    const b = button("rm-also-name", r.name, () => reveal(r.id));
    b.title = `Voir ${r.name} dans ${where}`;
    line.append(i ? ", " : "", b, ` (${where})`);
  });
  return line;
}

// A category, folded unless opened: its name, then how many of its resources are installed and the place of its
// weight (drawWeights); under its resources, those of other categories that serve it too (`also`). In the
// confirmation (`plan`), unfolded, with what will be installed (planItem), and no weight: the facts under it give
// the sizes.
function group(key, items, panels, plan = false, also = []) {
  const box = el("details", "rm-group");
  box.open = plan || openGroups.has(key);
  if (!plan) box.addEventListener("toggle", () => { if (box.open) openGroups.add(key); else openGroups.delete(key); });
  const line = el("summary");
  line.append(el("b", "", panels[key]));
  const n = plan ? 0 : items.filter(r => r.installed).length;
  if (n) {
    line.append(el("span", "rm-group-state", n < items.length ? `${n} sur ${items.length} installées`
      : n > 1 ? "installées" : "installée"));
  }
  if (!plan) {
    const size = el("span", "rm-group-size");
    size.dataset.key = key;
    size.title = "À télécharger";
    size.hidden = true;
    line.append(size);
  }
  box.append(line, ...items.map(r => (plan ? planItem : item)(r, panels)));
  if (also.length) box.append(alsoLine(also, panels));
  return box;
}

// The categories of `list` (resources), in the order of the panels, each drawn by group(): a resource under its
// first panel. In the list (not `plan`), a category also names the resources of others that serve it, and shows
// with those alone (Autour du mot).
function groups(list, panels, plan = false) {
  const by = new Map(Object.keys(panels).map(k => [k, { items: [], also: [] }]));
  for (const r of list) {
    by.get(r.panels[0])?.items.push(r);
    if (!plan) for (const k of r.panels.slice(1)) by.get(k)?.also.push(r);
  }
  return [...by].filter(([, g]) => g.items.length || g.also.length)
    .map(([key, g]) => group(key, g.items, panels, plan, g.also));
}

// "Tout annuler": every job stops and what it downloaded is deleted; installed resources stay. One click, no
// confirmation. `onError(text)` says why it failed.
function cancelAllButton(onError) {
  const b = button("rm-danger rm-cancel-all", "Tout annuler", async () => {
    b.disabled = true;
    try {
      takeSnapshot(await cancelAll());
    } catch (err) {
      b.disabled = false;
      onError(err.message);
    }
  });
  b.title = "Arrête l'installation et efface ce qu'elle a téléchargé ; les ressources déjà installées restent.";
  return b;
}

function overallBar(s) {
  const wrap = el("span", "rm-overall-bar");
  wrap.append(bar(s.overall, "Progression d'ensemble"), el("span", "", `${Math.round((s.overall || 0) * 100)}\u202f%`));
  return wrap;
}

// What the resources ticked in each category weigh to download, with their options: the server's estimate once it
// has answered, meanwhile the catalog's. Nothing for a category with none ticked.
function drawWeights(ids) {
  for (const size of box.querySelectorAll(".rm-group-size")) {
    const mine = ids.filter(id => groupOf(id) === size.dataset.key);
    size.hidden = !mine.length;
    size.textContent = mine.length
      ? formatSize(mine.reduce((sum, id) => sum + (plan?.downloads?.[id] ?? byId(id).estimate.download), 0)) : "";
  }
}

// What the selection costs, and the buttons; the categories' weights.
function drawFoot() {
  const foot = box?.querySelector(".rm-foot");
  if (!foot || view !== "list") return;  // an estimate that comes after "Installer la sélection…" changes nothing
  const ids = selection();
  drawWeights(ids);
  const text = el("p", "rm-total");
  if (!ids.length) {
    text.textContent = "Cochez les ressources à installer.";
  } else if (!plan) {
    text.textContent = "…";
  } else if (plan.error) {
    text.textContent = plan.error;
  } else {
    text.textContent = `${ids.length} ressource${ids.length > 1 ? "s" : ""} : ${formatSize(plan.download)} à télécharger,`
      + ` ${formatSize(plan.disk)} d'espace disque nécessaire${plan.free !== null ? ` (${formatSize(plan.free)} libres)` : ""}.`;
    if (!plan.enough) text.classList.add("err");
  }
  const go = button("rm-primary", "Installer la sélection…", () => confirmView(ids));
  go.disabled = !ids.length || !plan || Boolean(plan.error);
  const auto = button("", "Cocher les recommandées", () => {
    tickRecommended();
    drawList();
    askPlan();
  });
  auto.disabled = !recommended().some(id => !selected.has(id) && !indispensable(byId(id)));
  // Nothing ticked but the indispensable, and the options back to those installed or the defaults. What is
  // installed or under way stays.
  const none = button("", "Tout décocher", () => {
    selected = new Set();
    for (const id of Object.keys(chosen)) delete chosen[id];
    drawList();
    askPlan();
  });
  none.disabled = ids.every(id => indispensable(byId(id)));
  // Every resource that can be installed, with the options chosen; their categories unfold.
  const all = button("", "Tout cocher", () => {
    for (const id of tickable()) {
      selected.add(id);
      openGroups.add(groupOf(id));
    }
    drawList();
    askPlan();
  });
  all.disabled = tickable().every(id => selected.has(id) || indispensable(byId(id)));
  foot.replaceChildren(text, none, all, auto, go);
}

function drawList() {
  if (!box || !resources()) return;
  const s = resources();
  shape = shapeOf(s);
  const list = el("div", "rm-list");
  if (s.resources.some(r => r.job)) {
    const all = el("div", "rm-overall");
    all.append(el("span", "", s.busy ? "Progression d'ensemble" : "Installation arrêtée"));
    if (s.busy) all.append(overallBar(s));
    all.append(cancelAllButton(text => {
      message = text;
      drawList();
    }));
    list.append(all);
  }
  if (message) list.append(el("p", "rm-message rm-said", message));
  list.append(...groups(s.resources, s.panels));
  const scroll = box.querySelector(".rm-body");
  const top = scroll.scrollTop;
  scroll.replaceChildren(list);
  scroll.scrollTop = top;
  drawFoot();
}

// Redraws only the progress (the lines under the resources, the overall bar): redrawing the whole list at each poll
// would lose the focus and the open option lists.
function drawStates() {
  const s = resources();
  for (const r of s.resources) {
    const row = box.querySelector(`.rm-item[data-id="${r.id}"] .rm-state`);
    if (row) row.replaceWith(stateLine(r));
  }
  box.querySelector(".rm-overall-bar")?.replaceWith(overallBar(s));
}

const shapeOf = s => JSON.stringify([s.busy, s.resources.map(r =>
  [r.id, r.installed && [r.installed.version, r.installed.built], r.job?.status, r.job?.message, r.check?.checked])]);

// The confirmation.

async function confirmView(ids) {
  view = "confirm";
  const body = box.querySelector(".rm-body");
  box.querySelector(".rm-foot").replaceChildren();
  body.replaceChildren(el("p", "rm-total", "Calcul…"));
  let p;
  try {
    p = await estimate(ids, optionQuery(ids));
  } catch (err) {
    body.replaceChildren(el("p", "rm-total err", err.message));
    box.querySelector(".rm-foot").replaceChildren(button("", "Retour", backToList));
    return;
  }
  const wrap = el("div", "rm-confirm");
  wrap.append(el("h3", "", p.ids.length > 1 ? "Installer ces ressources ?" : "Installer cette ressource ?"));
  const list = el("div", "rm-plan");
  list.append(...groups(p.ids.map(byId), resources().panels, true));
  const facts = el("dl", "rm-facts");
  const fact = (term, value) => facts.append(el("dt", "", term), el("dd", "", value));
  fact("À télécharger", formatSize(p.download));
  fact("Espace disque nécessaire", formatSize(p.disk));
  fact("Espace libre", p.free === null ? "inconnu" : formatSize(p.free));
  wrap.append(list, facts);
  if (!p.enough) wrap.append(el("p", "rm-total err", "Pas assez d'espace libre sur le disque."));
  body.replaceChildren(wrap);
  body.scrollTop = 0;
  const ok = button("rm-primary", "Installer", async () => {
    ok.disabled = true;
    try {
      takeSnapshot(await install(p.ids, optionQuery(p.ids)));
      message = "";
      selected = new Set();
      for (const id of p.ids) openGroups.add(groupOf(id));  // their progress
      backToList();
    } catch (err) {
      ok.disabled = false;
      wrap.append(el("p", "rm-total err", err.message));
    }
  });
  ok.disabled = !p.enough || !p.ids.length;
  box.querySelector(".rm-foot").replaceChildren(button("", "Retour", backToList), ok);
  ok.focus();
}

function backToList() {
  view = "list";
  plan = null;
  drawList();
  askPlan();
}

// The resources that can be installed: available, neither installed nor under way; and the recommended among them.
const tickable = () => resources().resources.filter(r => r.available && !r.installed && !busyJob(r)).map(r => r.id);
const recommended = () => tickable().filter(id => byId(id).recommended);

// Ticks them, with their default options, and unfolds their categories.
function tickRecommended() {
  const ids = recommended();
  if (!ids.length) message = "Les ressources recommandées sont déjà installées.";
  for (const id of ids) {
    delete chosen[id];
    selected.add(id);
    openGroups.add(groupOf(id));
  }
}

// Opening and closing.

// Opens the manager. `select`: ids to tick; `auto`: the recommended set ticked, and nothing else.
export async function openManager({ select = [], auto = false } = {}) {
  if (!box) return;
  if (!resources()) await refreshResources();
  if (!resources()) return;
  message = "";
  if (auto) {
    selected = new Set();
    tickRecommended();
  }
  for (const id of select) {
    if (!byId(id)?.installed) selected.add(id);
    if (byId(id)) openGroups.add(groupOf(id));
  }
  for (const r of resources().resources) if (r.job) openGroups.add(r.panels[0]);  // the jobs' progress
  if (!box.matches(":popover-open")) box.showPopover();
  view = "list";
  plan = null;
  drawList();
  askPlan();
  const first = select.length && box.querySelector(`.rm-item[data-id="${select[0]}"]`);
  if (first) first.scrollIntoView({ block: "center" });
  else if (auto) box.querySelector(".rm-body").scrollTop = 0;
}

export function setupResources() {
  box = document.getElementById("resources-box");
  const head = el("div", "window-head");
  head.append(el("h2", "window-title", "Ressources"), button("window-close", "Fermer", () => box.hidePopover()));
  box.append(head, el("div", "rm-body"), el("div", "rm-foot"));
  box.addEventListener("toggle", e => {
    if (e.newState === "open") refreshResources();
  });
  onResources((s, before) => {
    if (!box.matches(":popover-open") || view !== "list") return;
    if (shapeOf(s) === shape) drawStates(); else drawList();
    if (before && JSON.stringify(before.resources.map(r => r.installed)) !== JSON.stringify(s.resources.map(r => r.installed))) askPlan();
  });
}

// The home page.

// The card the home page shows first (home.js, setHomeTop): with nothing installed, one sentence and the button
// that opens the manager with the recommended set ticked; while jobs run or wait, their progress and "Tout
// annuler". null when there is nothing to say.
export function homeCard(s) {
  if (!s) return null;
  const installed = s.resources.filter(r => r.installed);
  const jobs = s.resources.filter(r => r.job);
  if (installed.length && !jobs.length) return null;
  const card = el("section", "home-card home-wide rm-home");
  const buttons = el("div", "rm-home-buttons");
  if (!jobs.length) {
    buttons.append(button("rm-primary", "Installer les ressources", () => openManager({ auto: true })));
    card.append(el("h2", "", "Bienvenue dans Tableauteur Libre"),
      el("p", "home-msg", "Tableauteur Libre a besoin de données libres (dictionnaires, conjugaisons, livres du "
        + "domaine public) : vous les téléchargez une fois depuis leurs sites officiels, puis tout fonctionne sur "
        + "cette machine, sans connexion."), buttons);
    return card;
  }
  card.append(el("h2", "", s.busy ? "Installation en cours" : "Installation arrêtée"));
  if (s.busy) card.append(bar(s.overall, "Progression d'ensemble"));
  const list = el("ul", "rm-intro-list");
  for (const r of jobs) {
    const li = el("li");
    li.append(el("b", "", s.panels[r.panels[0]]), ` · ${r.name} — ${STATUS[r.job.status] || r.job.status}`,
      RUNNING.includes(r.job.status) ? ` · ${r.job.step || ""} · ${Math.round((r.job.fraction || 0) * 100)}\u202f%` : "",
      r.job.message ? el("span", "rm-desc", r.job.message) : "");
    list.append(li);
  }
  buttons.append(cancelAllButton(text => card.append(el("p", "home-msg err", text))),
    button("", "Voir les ressources", () => openManager()));
  card.append(list, buttons);
  return card;
}
