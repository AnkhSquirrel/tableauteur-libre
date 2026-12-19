// Verbiste (resource "verbiste"): the conjugation of a verb in Conjugaison. The server builds the compound tenses,
// the passive and the pronominal forms from Verbiste's simple tenses (tableauteur_libre/lookup/conjugation.py);
// this file draws them, a card per tense, and gives the shortcuts above them (toc.js).
import { lookup } from "../api.js";
import { el } from "../util/ui.js";

const SHORT = { active: "Active", passive: "Passive", pronominal: "Pronominale" };

const tocId = (voice, mood, tense) => `${voice.id}/${mood.id}/${tense.id}`;

function tenseCard(voice, mood, tense) {
  const card = el("section", tense.compound ? "conj-tense compound" : "conj-tense");
  card.dataset.toc = tocId(voice, mood, tense);
  const list = el("ul", "conj-rows");
  list.append(...tense.rows.map(r => el("li", "", r.text)));
  card.append(el("h5", "", tense.label), list);
  return card;
}

function voiceBlock(voice, several) {
  const block = el("section", "conj-voice");
  if (several) block.append(el("h3", "conj-voice-title", voice.label));
  for (const mood of voice.moods) {
    const part = el("div", "conj-mood");
    part.dataset.mood = mood.id;
    const grid = el("div", "conj-grid");
    grid.append(...mood.tenses.map(t => tenseCard(voice, mood, t)));
    part.append(el("h4", "conj-mood-title", mood.label), grid);
    block.append(part);
  }
  return block;
}

function auxText(data) {
  if (data.pronominal) return "Verbe pronominal : se conjugue avec être.";
  const also = data.also ? `, aussi avec ${data.also}` : "";
  return `Se conjugue avec ${data.aux}${also}.`;
}

// The rows of a tense: what Exemples searches. { voice, mood, tense } ids -> [{ person, text, forms }].
export function tenseRows(data, voiceId, moodId, tenseId) {
  const voice = data.voices.find(v => v.id === voiceId) || data.voices[0];
  const mood = voice?.moods.find(m => m.id === moodId);
  return mood?.tenses.find(t => t.id === tenseId)?.rows || [];
}

export const VERBISTE = {
  name: "Verbiste",
  resource: "verbiste",
  load: ({ word }) => lookup("conjugation", { w: word }),
  render(data) {
    const root = el("div", "conj");
    root.append(el("p", "conj-aux", auxText(data)));
    root.append(...data.voices.map(v => voiceBlock(v, data.voices.length > 1)));
    return root;
  },
  toc: data => data.voices.map(voice => ({
    title: SHORT[voice.id] || voice.label,
    voice: voice.id,
    rows: voice.moods.map(mood => ({
      id: mood.id, label: mood.label,
      lines: [false, true].map(compound => mood.tenses.filter(t => t.compound === compound)
        .map(t => ({ id: tocId(voice, mood, t), label: t.label }))).filter(line => line.length),
    })),
  })),
};
