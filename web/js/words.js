// The words the search box suggests: those already searched, then Lexique's words (api/lists/words,
// built by tableauteur_libre/resources/build_lexique.py), the most frequent in books first. Without Lexique,
// only the words already searched.
import { norm, plain } from "./util/text.js";

export const MIN_LETTERS = 2;  // one letter alone says too little
const MAX = 8;  // words suggested
const MAX_KNOWN = 3;  // of which already searched, at most: the list keeps its place

// What is compared with the letters typed: no accents either.
const fold = w => plain(norm(w));

// The list's text -> [{ word, key }]. Lines starting with "#" are not words.
export const parseWords = text => text.split("\n")
  .filter(line => line && !line.startsWith("#"))
  .map(word => ({ word, key: fold(word) }));

let loading = null;

// The list, asked once. Rejects if the server does not give it; the next call asks again.
export function loadWords() {
  loading ||= fetch("api/lists/words").then(async res => {
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return parseWords(await res.text());
  }).catch(err => {
    loading = null;
    throw err;
  });
  return loading;
}

// Up to MAX words starting as `typed` does: [{ word, known }]. `known`: the words
// already searched, the first ones to show first; `list`: from parseWords().
export function suggest(typed, known, list) {
  const start = fold(typed);
  if (start.length < MIN_LETTERS) return [];
  const found = [], seen = new Set();
  const add = (word, isKnown) => {
    const same = plain(word);
    if (seen.has(same)) return;
    seen.add(same);
    found.push({ word, known: isKnown });
  };
  for (const word of known) {
    if (found.length === MAX_KNOWN) break;
    if (fold(word).startsWith(start)) add(word, true);
  }
  for (const { word, key } of list) {
    if (found.length === MAX) break;
    if (key.startsWith(start)) add(word, false);
  }
  return found;
}
