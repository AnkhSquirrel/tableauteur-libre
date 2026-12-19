// Exemples follows Conjugaison: for a verb, it searches the forms of the tense Conjugaison shows (the passé simple
// it opens on, then the one last clicked, in either voice); for another word, or when Conjugaison has nothing, the
// word itself.
import { loadPanel } from "./panel.js";
import { tenseRows } from "./sources/verbiste.js";
import { state } from "./state.js";

const NAMES = { indicatif: "", subjonctif: "Subjonctif", conditionnel: "Conditionnel", imperatif: "Impératif",
                infinitif: "Infinitif", participe: "Participe", gerondif: "Gérondif" };

// "Passé simple", "Subjonctif présent", "Passé simple (passif)", from Conjugaison's data.
function tenseName(data, pick) {
  const voice = data.voices.find(v => v.id === pick.voice) || data.voices[0];
  const mood = voice.moods.find(m => m.id === pick.mood);
  const tense = mood?.tenses.find(t => t.id === pick.tense);
  if (!tense) return "";
  const prefix = NAMES[pick.mood] ?? mood.label;
  const name = prefix ? `${prefix} ${tense.label.toLowerCase()}` : tense.label;
  return voice !== data.voices[0] ? `${name} (${voice.label.toLowerCase()})` : name;
}

// The forms of a tense, each once ("ai pris", "as pris", "a pris"…).
function formsOf(data, pick) {
  const forms = tenseRows(data, pick.voice, pick.mood, pick.tense).flatMap(r => r.forms || []);
  return [...new Set(forms)];
}

// A search starts: Exemples waits for Conjugaison if `waitFor` (its load, a promise), else asks for the word.
export function startExamples(ex, query, token, waitFor = null) {
  ex.exBase = { query, token, ran: false, tense: null };
  if (!waitFor) return run(ex);
  waitFor.then(() => { if (token === state.token && !ex.exBase.ran) run(ex); });
}

// A tense shown in Conjugaison (toc.js's pick: the first one, or a click).
export function pickTense(ex, conj, pick) {
  const base = ex.exBase;
  if (!base || base.token !== state.token || !conj.data) return;
  const forms = formsOf(conj.data, pick);
  base.tense = forms.length ? { label: tenseName(conj.data, pick), forms } : null;
  run(ex);
}

function run(ex) {
  const { query, token, tense } = ex.exBase;
  ex.exBase.ran = true;
  const asked = { ...query, forms: tense?.forms, tense: tense?.label, rerun: () => run(ex) };
  return loadPanel(ex, asked, token);
}
