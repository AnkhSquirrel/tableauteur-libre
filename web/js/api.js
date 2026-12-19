// Every request to the local server: the page asks nothing of any other. Relative addresses, so the page works
// behind a reverse proxy at a sub-path. GET only reads; changes go by PUT, PATCH or DELETE
// (tableauteur_libre/handler.py).

const DOWN = "Le serveur local ne répond pas.";

// `path`'s answer as JSON. Throws an Error with a message to show; `status` on it: the HTTP status, 0 if the
// server did not answer.
async function ask(path, method = "GET", failure = "La demande a échoué") {
  let res;
  try { res = await fetch(path, { method }); } catch {
    throw Object.assign(new Error(DOWN), { status: 0 });
  }
  if (!res.ok) {
    let detail = "";
    try { detail = (await res.json()).error || ""; } catch { /* no reason given */ }
    throw Object.assign(new Error(detail || `${failure} (HTTP ${res.status}).`), { status: res.status });
  }
  return res.status === 204 ? null : res.json();
}

const query = pairs => new URLSearchParams(pairs.filter(([, v]) => v !== undefined && v !== null)).toString();

// A lookup in the local data (api/…): its JSON, or null if the server says it has no such entry (404).
// Throws as `ask` for anything else: 503 means its resource is not installed.
export async function lookup(name, params) {
  try {
    return await ask(`api/${name}?${query(Object.entries(params))}`);
  } catch (err) {
    if (err.status === 404) return null;
    throw err;
  }
}

// The words searched and how many times, the same for every browser: { words, counts }. `words`:
// [{ word, verb }], newest first; `counts`: a Map, word -> number of searches, the most searched first,
// or null if the server could not read them. Each of these calls resolves to that, and throws if the
// server does not answer.
async function askHistory(params = "", method = "GET") {
  const { words, counts } = await ask("history" + params, method);
  return { words, counts: counts && new Map(Object.entries(counts)) };
}
export const getHistory = () => askHistory();
// A search of `word`: first in the history, and one more search in the counts. `verb`: whether it is
// one (true or false), or null if not known.
export const addToHistory = (word, verb) => askHistory(
  "?" + query([["word", word], ["verb", verb === null ? null : verb ? 1 : 0]]), "PATCH");
export const deleteHistory = () => askHistory("", "DELETE");

// The order of preference of the sources, the same for every browser: { panel: { order, off } }, names of
// sources (order.js), for the panels where one was chosen.
export const getSources = () => ask("sources");

// Chooses that of one panel.
export async function setSources(panel, order, off) {
  const params = new URLSearchParams([["panel", panel], ...order.map(s => ["order", s]), ...off.map(s => ["off", s])]);
  await ask("sources?" + params, "PATCH", "L'ordre des sources n'a pas pu être changé");
}

// The server's settings, the same for every browser: { keep_downloads }.
export const getSettings = () => ask("settings");
export const setSetting = (name, on) =>
  ask("settings?" + query([["name", name], ["value", on ? 1 : 0]]), "PATCH", "Le réglage n'a pas pu être changé");

// Bytes on the server's disk: { history, counts, resources: { id: bytes }, downloads, total }.
export const getSizes = () => ask("sizes");

// The resource manager (resources.js): the catalog, each resource's state, the free space. See
// tableauteur_libre/resources/jobs.py for the states.
export const getResources = () => ask("resources");
export const getCredits = () => ask("credits");

// The query naming `ids` and their options, { id: { name: value } }.
const resourceQuery = (ids, options) => query([
  ...ids.map(id => ["id", id]),
  ...Object.entries(options).flatMap(([id, opts]) => Object.entries(opts).map(([k, v]) => ["opt", `${id}.${k}=${v}`])),
]);

// What installing `ids` (and their missing dependencies) costs: { ids, download, built, disk, free, enough }.
export const estimate = (ids, options = {}) => ask("resources/estimate?" + resourceQuery(ids, options));

// Queues `ids` (their dependencies too) with their options. The server answers 409, with a reason, if the disk is
// short of space.
export const install = (ids, options = {}) => ask("resources?" + resourceQuery(ids, options), "PUT",
  "L'installation n'a pas pu commencer");

// cancel, retry, resume, update or check (a request to the resource's site for its last version: only on demand).
export const resourceAction = (id, action) =>
  ask(`resources/${encodeURIComponent(id)}?action=${action}`, "PATCH", "L'action a échoué");

// Stops every installation and forgets it, with what it had downloaded; what is installed stays.
export const cancelAll = () => ask("resources?action=cancel", "PATCH", "L'annulation a échoué");

export const removeResource = id =>
  ask(`resources/${encodeURIComponent(id)}`, "DELETE", "La ressource n'a pas pu être supprimée");
