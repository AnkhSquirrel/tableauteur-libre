// String helpers shared by the sources, the panels and the chart.

// "se lever" -> "lever", "s'asseoir" -> "asseoir"
export const stripPronoun = w => w.replace(/^(se\s+|s['’])/i, "");

// Comparison form of a text: no accents, no zero-width chars, single spaces, lower case.
export const norm = s => (s || "").replace(/[\u200b-\u200d\u2060\ufeff]/g, "")
  .normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\s+/g, " ").trim().toLowerCase();

// 53248 -> "53,2 ko"
export function formatSize(bytes) {
  const units = ["o", "ko", "Mo", "Go"];
  let n = bytes, i = 0;
  while (n >= 999.95 && i < units.length - 1) { n /= 1000; i++; }  // 999.95 would be shown as 1000
  return `${n.toLocaleString("fr-FR", { maximumFractionDigits: 1 })}\u00a0${units[i]}`;
}

// "cœur" and "coeur" are one word, as are the two apostrophes. Accents still count.
export const plain = w => w.replace(/œ/g, "oe").replace(/æ/g, "ae").replace(/’/g, "'");

// What the user typed -> the word searched (as clean in tableauteur_libre/text.py). Lexique only knows the
// straight apostrophe; phone keyboards type the curly one.
export const cleanWord = s => s.replace(/’/g, "'").replace(/\s+/g, " ").trim().toLowerCase();
