// Usage follows Synonymes: it plots the word against the closest synonyms of the source Synonymes shows (the first
// five of its ranking), once Synonymes has loaded, and again when its header's button shows another source.
import { loadPanel } from "./panel.js";
import { state } from "./state.js";

const MAX_SYNONYMS = 5;

const closest = data => (data?.closest || []).map(r => r.word).slice(0, MAX_SYNONYMS);

// A search starts: Usage waits for Synonymes' load (`synLoad`, a promise of { source, data } or null), if any.
export function startUsage(usage, query, token, synLoad = null) {
  usage.usageBase = { query, token };
  if (!synLoad) return run(usage, []);
  synLoad.then(shown => { if (token === state.token) run(usage, closest(shown?.data)); });
}

// Synonymes shows another source (its header's button).
export function synonymsShown(usage, shown) {
  const base = usage.usageBase;
  if (base && base.token === state.token) run(usage, closest(shown.data));
}

function run(usage, synonyms) {
  const { query, token } = usage.usageBase;
  return loadPanel(usage, { ...query, synonyms }, token);
}
