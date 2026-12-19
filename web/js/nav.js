// Searches go through the URL hash, so Back/Forward and bookmarks work.
import { cleanWord } from "./util/text.js";

let runSearch = () => {};

// app.js registers the function that runs a search.
export function onSearch(fn) { runSearch = fn; }

export function go(raw) {
  const word = cleanWord(raw);
  if (!word) return;
  const hash = "#" + encodeURIComponent(word);
  if (location.hash === hash) runSearch(word); else location.hash = hash;
}

export function wordFromHash() {
  try { return decodeURIComponent(location.hash.slice(1)); } catch { return location.hash.slice(1); }
}

// Typing anywhere (outside a text field) types in the search box: a letter replaces
// the word there, "/" only selects it.
export function typeToSearch(e) {
  if (e.defaultPrevented || e.isComposing) return;
  // AltGr, which types "œ" on some keyboards, counts as Ctrl+Alt on Windows.
  if (e.metaKey || ((e.ctrlKey || e.altKey) && !e.getModifierState("AltGraph"))) return;
  const t = e.target;
  // A radio button (theme-menu.js) and a checkbox (source-menu.js, resources.js) take no text.
  if (t && !/^(radio|checkbox|range)$/.test(t.type) && (/^(INPUT|TEXTAREA|SELECT)$/i.test(t.tagName) || t.isContentEditable)) return;
  const letter = /^\p{L}$/u.test(e.key);
  const dead = e.key === "Dead";  // "^" before "e": left to the browser, which writes "ê" in the box
  if (!letter && !dead && e.key !== "/") return;
  if (!dead) e.preventDefault();
  const input = document.getElementById("q");
  input.focus();
  // Written here, so the first letter is not lost while the focus moves.
  if (letter) {
    input.setRangeText(e.key, 0, input.value.length, "end");
    input.dispatchEvent(new Event("input"));  // setRangeText sends none, and the suggestions wait for it
  } else {
    input.select();
  }
}
