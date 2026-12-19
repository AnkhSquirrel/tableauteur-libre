// The "Thème" button of the settings menu and its drop-down list (settings.js). The list stays open
// after a choice, to try several.
import { save } from "./util/storage.js";
import { el } from "./util/ui.js";

const KEY = "tableauteur-libre.theme";  // read by theme.js when the page loads
const DEFAULT = "light";
// Name in css/themes.css -> name shown. One column per group.
const THEMES = {
  Clairs: { light: "Clair", sepia: "Sépia", apricot: "Abricot", lemon: "Citron",
            forest: "Forêt", sky: "Ciel", lavender: "Lavande", rose: "Rose" },
  Sombres: { dark: "Sombre", black: "Noir", night: "Nuit", ocean: "Océan",
             fir: "Sapin", coffee: "Café", burgundy: "Bordeaux", plum: "Prune" },
};
const LABELS = Object.assign({}, ...Object.values(THEMES));

// A dot with the theme's colours.
function swatch(theme) {
  const dot = el("span", "swatch");
  dot.dataset.theme = theme;
  return dot;
}

export function setupThemes() {
  const root = document.documentElement;
  const list = document.getElementById("theme-list");
  // A saved name that is no longer a theme shows the light one.
  let current = Object.hasOwn(LABELS, root.dataset.theme) ? root.dataset.theme : DEFAULT;

  const showCurrent = () =>
    document.getElementById("theme-name").replaceChildren(swatch(current), LABELS[current]);

  const option = ([theme, label]) => {
    const radio = el("input");
    radio.type = "radio";
    radio.name = "theme";
    radio.value = theme;
    radio.autocomplete = "off";
    radio.checked = theme === current;
    radio.addEventListener("change", () => {
      current = root.dataset.theme = theme;
      save(KEY, theme);
      showCurrent();
    });
    const row = el("label");
    row.append(radio, label, swatch(theme));
    return row;
  };
  for (const [title, themes] of Object.entries(THEMES)) {
    const group = el("div");
    group.append(el("div", "theme-group", title), ...Object.entries(themes).map(option));
    list.append(group);
  }
  showCurrent();

  list.addEventListener("toggle", e => {
    if (e.newState !== "open") return;
    list.querySelector("input:checked").focus();  // the arrow keys go through the themes
  });
}
