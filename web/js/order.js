// The order of preference of a panel's sources, chosen in the settings menu: the first is asked
// first, the others are its fallbacks, and those switched off are never asked. It is the
// server's, the same for every browser, read once at start-up (app.js): another browser's choice
// applies here after a reload. No DOM.
import { getSources, setSources } from "./api.js";
import { PANELS } from "./config.js";

// `sources` by preference, as `saved` by the server, { order, off } (names of sources), or
// undefined before any choice: { all, used }. One it does not name (a source added since) comes last, used,
// unless it is off by default (`off: true` in its file: a source that goes on the network).
export function arrange(sources, { order = [], off = null } = {}) {
  const place = s => order.includes(s.name) ? order.indexOf(s.name) : order.length;
  const all = [...sources].sort((a, b) => place(a) - place(b));
  const isOff = s => off ? off.includes(s.name) || (s.off && !order.includes(s.name)) : Boolean(s.off);
  const used = all.filter(s => !isOff(s));
  return { all, used: used.length ? used : all };
}

// The panels with a choice to make: { src, all }. `src`: the panel (config.js); `all`: its sources by preference,
// those switched off included. src.used, which the panel reads, has the others.
export const CHOICES = PANELS.filter(panel => panel.sources.length > 1).map(panel => ({ src: panel, all: panel.sources }));
const DEFAULTS = CHOICES.map(({ src }) => src.sources);
for (const panel of PANELS) panel.used = arrange(panel.sources).used;

let changes = 0;  // made here
let saving = Promise.resolve();  // they are sent one after the other: the server keeps the last

function apply(choice, { all, used }) {
  choice.all = all;
  choice.src.used = used;
}

// Takes the server's order: at start-up, and after a choice it did not save. Without an answer, the last known one stays.
export async function refreshOrder() {
  const before = changes;
  let saved;
  try {
    await saving;
    saved = await getSources();
  } catch { return; }
  if (before !== changes) return;  // older than what was chosen here meanwhile
  CHOICES.forEach((choice, i) => apply(choice, arrange(DEFAULTS[i], saved[choice.src.id])));
}

// Chooses an order, { all, used }, for the next searches. Rejects, and takes back the server's, if it is not saved.
export async function chooseOrder(choice, { all, used }) {
  changes++;
  apply(choice, { all, used });
  const names = list => list.map(s => s.name);
  const job = saving.then(() => setSources(choice.src.id, names(all), names(all.filter(p => !used.includes(p)))));
  saving = job.catch(() => {});
  try {
    await job;
  } catch (err) {
    await refreshOrder();
    throw err;
  }
}

// The same text for the same sources used in the same order.
export const orderKey = () => JSON.stringify(CHOICES.map(({ src }) => src.used.map(s => s.name)));
