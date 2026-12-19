// The list of words suggested under the search box while typing (words.js).
// Nothing is chosen until an arrow is pressed: Enter searches what is typed.
import { knownWords } from "./history.js";
import { go } from "./nav.js";
import { el } from "./util/ui.js";
import { loadWords, MIN_LETTERS, suggest } from "./words.js";

export function setupSuggest() {
  const input = document.getElementById("q");
  const form = document.getElementById("search");
  const box = el("ul", "suggest");
  box.id = "suggest";
  box.setAttribute("role", "listbox");
  box.setAttribute("aria-label", "Mots proposés");
  box.hidden = true;
  form.append(box);
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-autocomplete", "list");
  input.setAttribute("aria-controls", box.id);
  input.setAttribute("aria-expanded", "false");

  let words = [];  // shown
  let active = -1;  // the one chosen with the arrows, -1 for none
  let turn = 0;  // a list loaded late must not reopen a box since closed

  function choose(i) {
    active = i;
    [...box.children].forEach((option, n) => option.setAttribute("aria-selected", String(n === i)));
    if (i < 0) input.removeAttribute("aria-activedescendant");
    else input.setAttribute("aria-activedescendant", box.children[i].id);
  }

  function show(found) {
    words = found.map(f => f.word);
    box.replaceChildren(...found.map(({ word, known }, i) => {
      const option = el("li", "", word);
      option.id = `suggest-${i}`;
      option.setAttribute("role", "option");
      if (known) option.append(el("span", "suggest-known", "déjà cherché"));
      return option;
    }));
    box.hidden = !found.length;
    input.setAttribute("aria-expanded", String(!box.hidden));
    choose(-1);
  }

  function close() {
    turn++;
    show([]);
  }

  function pick(word) {
    close();
    go(word);
  }

  async function update() {
    const n = ++turn;
    const typed = input.value;
    if (typed.trim().length < MIN_LETTERS) return show([]);
    let list = [];
    const job = loadWords();
    // The words already searched do not wait for the list.
    show(suggest(typed, knownWords(), list));
    try { list = await job; } catch { return; }
    if (n === turn) show(suggest(typed, knownWords(), list));
  }

  input.addEventListener("input", update);
  input.addEventListener("blur", close);
  input.addEventListener("keydown", e => {
    if (box.hidden || e.isComposing) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      // Round and round, through "none".
      const step = e.key === "ArrowDown" ? 1 : -1;
      choose((active + 1 + step + words.length + 1) % (words.length + 1) - 1);
    } else if (e.key === "Enter" && active >= 0) {
      e.preventDefault();  // else the form searches what is typed
      pick(words[active]);
    } else if (e.key === "Escape") {
      e.preventDefault();  // else the browser empties the box
      close();
    }
  });
  // Keeps the focus in the box, which would close the list before the click.
  box.addEventListener("mousedown", e => e.preventDefault());
  box.addEventListener("click", e => {
    const option = e.target.closest("li");
    if (option) pick(words[[...box.children].indexOf(option)]);
  });
  form.addEventListener("submit", close);
  window.addEventListener("hashchange", close);
}
