// What the server says of the resources (GET /resources): the catalog, what is installed, the jobs under way. Asked
// at start-up, after each action, and every 5 seconds while a job runs (then once more, to see it end); a page
// reloaded meanwhile finds the job where it is. The header's badge shows the overall progress while a job runs.
import { getResources } from "./api.js";
import { el } from "./util/ui.js";

const POLL = 5000;  // ms between two requests while a job runs

let snapshot = null;  // the last answer, null before the first
let timer = 0;
let asked = null;  // the request under way
const listeners = [];

// `fn(snapshot, before)` after each answer (before: the previous one, or null), from the first on.
export function onResources(fn) {
  listeners.push(fn);
  if (snapshot) fn(snapshot, null);
}

export const resources = () => snapshot;

// The resource `id` as GET /resources describes it, or undefined.
export const resourceOf = id => snapshot?.resources.find(r => r.id === id);

export const isInstalled = id => Boolean(resourceOf(id)?.installed);

// This version can install it (the server has its builder).
export const isAvailable = id => Boolean(resourceOf(id)?.available);

// Its name ("Wiktionnaire"), or the id while the catalog is not known.
export const nameOf = id => resourceOf(id)?.name || id;

// Its category: the first panel it feeds ("Définition"), as the manager and Stockage group the resources; "" while
// the catalog is not known.
export const panelOf = id => snapshot?.panels[resourceOf(id)?.panels[0]] || "";

// The ids installed, as a text that changes when one is installed or removed.
export const installedKey = () => (snapshot?.resources || []).filter(r => r.installed).map(r => r.id).join(",");

// Takes an answer that the server sent to an action (install, cancel…): it is the same as GET /resources.
export function takeSnapshot(answer) {
  const before = snapshot;
  snapshot = answer;
  for (const fn of listeners) fn(snapshot, before);
  schedule();
}

// Asks the server again. Resolves to the snapshot, or to the last one if the server does not answer.
export function refreshResources() {
  asked ||= getResources().then(takeSnapshot, () => {}).finally(() => { asked = null; });
  return asked.then(() => snapshot);
}

function schedule() {
  clearTimeout(timer);
  if (snapshot?.busy && !document.hidden) timer = setTimeout(refreshResources, POLL);
}

// A progress bar, 0 to 1 (null: not known, it moves without end). Its text says it for screen readers.
export function bar(fraction, label = "") {
  const outer = el("span", "bar");
  outer.setAttribute("role", "progressbar");
  if (label) outer.setAttribute("aria-label", label);
  const inner = el("span");
  outer.append(inner);
  if (fraction === null || fraction === undefined) {
    outer.classList.add("bar-unknown");
  } else {
    const pct = Math.round(Math.max(0, Math.min(1, fraction)) * 100);
    outer.setAttribute("aria-valuenow", String(pct));
    outer.setAttribute("aria-valuemin", "0");
    outer.setAttribute("aria-valuemax", "100");
    inner.style.setProperty("--w", `${pct}%`);
  }
  return outer;
}

// The header's badge: shown while a job runs, with the overall progress; a click opens the manager.
function showBadge(s, open) {
  const badge = document.getElementById("job-badge");
  if (!badge) return;
  const running = s.resources.find(r => r.job && ["downloading", "building"].includes(r.job.status));
  badge.hidden = !s.busy;
  if (!s.busy) return;
  const pct = Math.round((s.overall || 0) * 100);
  badge.replaceChildren(bar(s.overall, "Progression des installations"), el("span", "", `${pct}\u202f%`));
  badge.title = running ? `${running.name} : ${running.job.step || "…"} (cliquer pour voir les ressources)` : "Ressources en attente";
  badge.onclick = open;
}

// `open()` opens the resource manager (the badge's click).
export function setupProgress(open) {
  onResources(s => showBadge(s, open));
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && snapshot?.busy) refreshResources();
  });
  return refreshResources();
}
