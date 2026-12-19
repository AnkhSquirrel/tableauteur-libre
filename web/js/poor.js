// "Poor" words: verbs and nouns so general that a novel usually gains from a more precise one. Shown above
// Définition (advice-lines.js), on the word in the history (history.js), on the home page (home.js) and in the
// répertoire de conseils (advice.js). How to do without each of them is in rewrites.js: a word added here needs
// its entry there. No DOM.
//
// Sources: the words and their levels are those of Tableauteur, the project Tableauteur Libre succeeds. Level 1:
// the words every writing guide names; 3: those only some name. To change the level of a word, move it to
// another line.
import { norm, stripPronoun } from "./util/text.js";

const VERBS = {
  1: ["être", "avoir", "faire", "dire", "aller", "mettre", "prendre", "voir", "pouvoir", "vouloir"],
  2: ["donner", "trouver", "sembler"],
  3: ["sentir", "tenir", "venir", "finir", "commencer", "devoir", "paraître", "rester", "demeurer"],
};
const NOUNS = {
  1: ["chose", "truc"],
  2: ["personne", "machin", "bidule", "schmilblick"],
  3: ["gens", "homme", "monde", "trucmuche", "toutim"],
};

const LEVELS = { 1: "à remplacer presque toujours", 2: "souvent à remplacer", 3: "à surveiller" };
const KINDS = { verb: "Verbe", noun: "Nom" };

const index = new Map();  // comparison form of the word -> { word, kind, level }
function add(kind, lists) {
  for (const [level, words] of Object.entries(lists))
    for (const word of words) index.set(norm(word), { word, kind, level: Number(level) });
}
add("verb", VERBS);
add("noun", NOUNS);

// { word: as listed above, kind: "verb" | "noun", level: 1 to 3 }, or null if the word is not a poor one.
// Takes "se trouver", "etre" and "choses", but not conjugated forms: the page asks with the verb they are of.
export function poorOf(word) {
  const w = norm(stripPronoun(word || ""));
  const found = index.get(w);
  if (found) return found;
  const singular = w.endsWith("s") ? index.get(w.slice(0, -1)) : null;
  return singular && singular.kind === "noun" ? singular : null;
}

// Every poor word, as poorOf answers: the verbs, then the nouns, each by level.
export const poorWords = () => [...index.values()];

// What the page says of a poor word, from poorOf's answer: the line above Définition, its level in words, and
// the tooltip (line and history).
export const poorLabel = ({ kind }) => `${KINDS[kind]} pauvre`;
export const poorLevel = ({ level }) => `niveau ${level} sur 3`;
export const poorTip = poor => `${poorLabel(poor)}, ${poorLevel(poor)} : ${LEVELS[poor.level]}`;
