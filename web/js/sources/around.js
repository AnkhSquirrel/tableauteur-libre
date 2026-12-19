// Autour du mot: the words found near the word in Project Gutenberg's books (resource "gutenberg", the
// log-likelihood of tableauteur_libre/lookup/around.py, drawn with bars), or the words the Wiktionnaire derives
// from it and relates to it; under both, the Wiktionnaire's etymology, credited apart when the panel's source is
// Gutenberg.
import { lookup } from "../api.js";
import { go } from "../nav.js";
import { rankingList } from "../util/ranking.js";
import { button, el } from "../util/ui.js";

const SHOWN = 40;  // derived words shown before "n autres"

const ask = (source, { word, info }) => lookup("around", { w: word, source, lemma: info?.lemma || "" });

function wordLine(words) {
  const line = el("p", "around-words");
  words.forEach((w, i) => {
    if (i) line.append(", ");
    line.append(button("syn-word", w, () => go(w)));
  });
  return line;
}

// A long list (the idioms of "maison"): the first SHOWN, the others in a fold.
function wordList(title, words) {
  if (!words.length) return [];
  const out = [el("h3", "", title), wordLine(words.slice(0, SHOWN))];
  if (words.length > SHOWN) {
    const more = el("details", "around-more");
    more.append(el("summary", "", `${words.length - SHOWN} autres`), wordLine(words.slice(SHOWN)));
    out.push(more);
  }
  return out;
}

// `credit`: the Wiktionnaire's name and licence under the etymology, when the panel's footer names another source.
function etymology(data, credit) {
  if (!data.etymology.length) return [];
  const out = [el("h3", "", "Étymologie")];
  const titled = data.etymology.length > 1;
  for (const e of data.etymology) {
    const p = el("p", "around-etym");
    if (titled) p.append(el("span", "around-etym-pos", `${e.title}. `));
    p.append(e.text);
    out.push(p);
  }
  if (credit) {
    const line = el("p", "around-credit", "Wiktionnaire (");
    const a = el("a", "", "page de l'entrée");
    a.href = data.url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    line.append(a, ") · CC BY-SA 4.0");
    out.push(line);
  }
  return out;
}

export const GUTENBERG_AROUND = {
  name: "Project Gutenberg",
  resource: "gutenberg",
  load: query => ask("gutenberg", query),
  render(data) {
    const root = el("div", "around");
    root.append(el("h3", "", "Mots associés"),
      el("p", "around-sub", `Dans ${data.sentences.toLocaleString("fr-FR")} phrases de ${data.books} livres, à cinq mots ou moins`),
      rankingList(data.words, {
        number: () => "",
        tip: r => `${r.word} : ${r.count} fois près du mot (log-vraisemblance ${r.score.toLocaleString("fr-FR")})`,
      }),
      ...etymology(data, true));
    return root;
  },
};

export const WIKTIONNAIRE_AROUND = {
  name: "Wiktionnaire",
  resource: "wiktionnaire",
  load: query => ask("wiktionnaire", query),
  render(data) {
    const root = el("div", "around");
    root.append(...wordList("Dérivés", data.derived), ...wordList("Apparentés", data.related), ...etymology(data, false));
    return root;
  },
  link: (query, data) => data?.url,
};
