// The settings menu (gear at the right end of the header): the theme, the sources, the resources (opens the
// manager), "Stockage" (the space each resource takes, under its category, the history, the counts, and the files
// downloaded: their space, whether to keep them, and a "?" that says what they are) and the credits. All but the theme are for every browser. The menu and its lists are popovers: the browser opens
// them, and closes them on Escape or a click elsewhere in the page (a list: elsewhere in the menu too).
import { getSettings, getSizes, setSetting } from "./api.js";
import { openCredits } from "./credits.js";
import { clearHistory } from "./history.js";
import { nameOf, panelOf } from "./progress.js";
import { openManager } from "./resources.js";
import { setupSources } from "./source-menu.js";
import { setupThemes } from "./theme-menu.js";
import { hideTip, makeTip } from "./tip.js";
import { savedSize } from "./util/storage.js";
import { formatSize } from "./util/text.js";
import { el } from "./util/ui.js";

let asked = 0;  // requests for the sizes: only the last one's answer is shown

const sizeText = bytes => Number.isFinite(bytes) ? formatSize(bytes) : "–";

function sizeRow(label, bytes) {
  const row = el("p", "size-row", label);
  row.append(el("span", "size", sizeText(bytes)));
  return row;
}

// The installed resources (the server sends them in the catalog's order), under their categories, the first panel
// each feeds: "Synonymes", then "Dictionnaire des synonymes" and "WOLF".
function resourceRows(sizes) {
  const groups = new Map();
  for (const [id, bytes] of Object.entries(sizes)) {
    const panel = panelOf(id);
    if (!groups.has(panel)) groups.set(panel, []);
    groups.get(panel).push(sizeRow(nameOf(id), bytes));
  }
  return [...groups].flatMap(([panel, rows]) => panel ? [el("p", "size-group", panel), ...rows] : rows);
}

async function showSizes() {
  const n = ++asked;
  let sizes = {};
  try { sizes = await getSizes(); } catch { /* shown as unknown */ }
  if (n !== asked) return;
  document.getElementById("history-size").textContent = sizeText(sizes.history);
  document.getElementById("counts-size").textContent = sizeText(sizes.counts);
  document.getElementById("total-size").textContent = sizeText(sizes.total + savedSize());  // this browser's is not on the server
  const rows = resourceRows(sizes.resources || {});
  if (!rows.length) rows.push(el("p", "size-row", "Aucune ressource installée."));
  document.getElementById("storage-resources").replaceChildren(...rows);
  document.getElementById("downloads-line").hidden = !sizes.downloads;
  document.getElementById("downloads-size").textContent = sizeText(sizes.downloads);
}

async function showKeep() {
  const box = document.getElementById("keep-downloads");
  try { box.checked = Boolean((await getSettings()).keep_downloads); } catch { /* left as it is */ }
}

// A drop-down list of the menu: under its button, as wide as it; it scrolls in a low window.
function dropDown(list) {
  const button = document.querySelector(`[popovertarget="${list.id}"]`);
  const place = () => {
    const r = button.getBoundingClientRect();
    list.style.top = `${r.bottom + 4}px`;
    list.style.left = `${r.left}px`;
    list.style.width = `${r.width}px`;
    list.style.maxHeight = `${innerHeight - r.bottom - 12}px`;
  };
  list.addEventListener("beforetoggle", e => { if (e.newState === "open") place(); });
  window.addEventListener("resize", () => { if (list.matches(":popover-open")) place(); });
}

// `onClose` is called each time the menu closes.
export function setupSettings(onClose) {
  const gear = document.getElementById("settings");
  const menu = document.getElementById("settings-menu");
  const msg = document.getElementById("settings-msg");  // each list has its own messages: an open one covers the menu
  const sourcesMsg = document.getElementById("sources-msg");

  // Under the gear, right edges aligned.
  const place = () => {
    const r = gear.getBoundingClientRect();
    menu.style.top = `${r.bottom + 6}px`;
    menu.style.right = `${document.documentElement.clientWidth - r.right}px`;
  };
  menu.addEventListener("beforetoggle", e => {
    if (e.newState !== "open") return;
    sourcesMsg.textContent = "";
    place();
    showSources();
  });
  menu.addEventListener("toggle", e => { if (e.newState === "closed") onClose(); });
  window.addEventListener("resize", place);

  menu.querySelectorAll(".drop-list").forEach(dropDown);
  setupThemes();
  const showSources = setupSources(text => { sourcesMsg.textContent = text; });
  document.getElementById("resources-button").addEventListener("click", () => openManager());
  document.getElementById("credits-button").addEventListener("click", openCredits);
  const storage = document.getElementById("storage-list");
  storage.addEventListener("beforetoggle", e => {
    if (e.newState !== "open") return;
    msg.textContent = "";
    showSizes();
    showKeep();
  });

  // What the files downloaded are, and what keeping them changes: a "?" after the box. The bubble is in the list,
  // and closes with it.
  const keepTip = makeTip("keep-info", "Les fichiers téléchargés", storage);
  keepTip.tip.append(el("p", "", "Chaque ressource est d'abord téléchargée depuis son site, puis convertie en une "
    + "base de données : seule la base sert aux recherches."),
  el("p", "", "Case décochée (par défaut) : les fichiers téléchargés sont effacés dès que la base est prête, pour "
    + "libérer de la place."),
  el("p", "", "Case cochée : ils restent sur le disque, et réinstaller la ressource (avec d'autres options, par "
    + "exemple) ne les télécharge pas de nouveau."),
  el("p", "", "Le choix vaut pour les installations suivantes."));
  document.getElementById("keep-line").append(keepTip.badge);
  storage.addEventListener("toggle", e => { if (e.newState === "closed") hideTip(keepTip); });

  document.getElementById("clear-history").addEventListener("click", async () => {
    try {
      await clearHistory();
      msg.textContent = "Historique effacé.";
    } catch {
      msg.textContent = "L'historique n'a pas pu être effacé.";
    }
    showSizes();
  });

  const keep = document.getElementById("keep-downloads");
  keep.addEventListener("change", async () => {
    try {
      keep.checked = Boolean((await setSetting("keep_downloads", keep.checked)).keep_downloads);
      msg.textContent = keep.checked ? "Les prochains fichiers téléchargés seront gardés."
        : "Les prochains fichiers téléchargés seront effacés une fois la ressource installée.";
    } catch (err) {
      keep.checked = !keep.checked;
      msg.textContent = err.message;
    }
  });
}
