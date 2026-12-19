// A "?" badge and its bubble, for the tenses (tense-tip.js), the poor words, the present participles, the adverbs
// in "-ment", the paronyms and the criticised uses (advice-lines.js), the downloads kept (settings.js). The bubble
// is a popover, in the top layer, so a scrolling zone does not clip it. Hover or focus shows it, a click pins it
// open. The caller places the badge and fills `tip`, with the text of advice-body.js; the styles are in
// css/panel.css.
import { button, el } from "./util/ui.js";

let shown = null;  // what makeTip returned for the open bubble
let count = 0;

document.addEventListener("pointerdown", e => {
  if (shown && !shown.badge.contains(e.target) && !shown.tip.contains(e.target)) hideTip(shown);
});
document.addEventListener("keydown", e => { if (e.key === "Escape") hideTip(shown); });
window.addEventListener("resize", () => { if (shown) place(shown); });
document.addEventListener("scroll", () => { if (shown) place(shown); }, true);

// `className`: of the badge; `label`: what the bubble tells, for screen readers; `parent`: where the bubble goes in
// the page: inside a popover (a list of the settings menu), so that a click in the bubble does not close it.
// Returns { badge, tip, pinned, timer }.
export function makeTip(className, label, parent = document.body) {
  const badge = button(className, "?");
  badge.setAttribute("aria-label", label);
  badge.setAttribute("aria-expanded", "false");
  const tip = el("div", "help-tip");
  tip.id = `help-tip-${++count}`;
  tip.setAttribute("popover", "manual");
  badge.setAttribute("aria-controls", tip.id);
  parent.append(tip);
  const i = { badge, tip, pinned: false, timer: 0 };
  const later = () => {  // leaves time to move the pointer from the badge to the bubble
    clearTimeout(i.timer);
    i.timer = setTimeout(() => { if (!i.pinned && document.activeElement !== badge) hideTip(i); }, 200);
  };
  badge.addEventListener("mouseenter", () => showTip(i));
  badge.addEventListener("mouseleave", later);
  badge.addEventListener("focus", () => showTip(i));
  badge.addEventListener("blur", later);
  badge.addEventListener("click", () => {
    const pin = !i.pinned;
    if (pin) { showTip(i); i.pinned = true; } else hideTip(i);
  });
  tip.addEventListener("mouseenter", () => clearTimeout(i.timer));
  tip.addEventListener("mouseleave", later);
  return i;
}

function showTip(i) {
  clearTimeout(i.timer);
  if (!i.badge.isConnected) return;
  if (shown && shown !== i) hideTip(shown);
  if (!i.tip.matches(":popover-open")) i.tip.showPopover();
  i.badge.setAttribute("aria-expanded", "true");
  shown = i;
  place(i);
}

export function hideTip(i) {
  if (!i) return;
  clearTimeout(i.timer);
  i.pinned = false;
  if (i.tip.matches(":popover-open")) i.tip.hidePopover();
  i.badge.setAttribute("aria-expanded", "false");
  if (shown === i) shown = null;
}

// Closes the bubble open, if any: going back to the home page (app.js) is neither a click nor Escape.
export function hideTips() { hideTip(shown); }

// Under the badge, inside the window; above it if there is no room below.
function place(i) {
  const r = i.badge.getBoundingClientRect();
  const t = i.tip;
  const w = t.offsetWidth, h = t.offsetHeight, m = 8;
  t.style.left = `${Math.max(m, Math.min(r.left - 12, innerWidth - w - m))}px`;
  let top = r.bottom + 6;
  if (top + h > innerHeight - m && r.top - 6 - h >= m) top = r.top - 6 - h;
  t.style.top = `${Math.max(m, Math.min(top, innerHeight - h - m))}px`;
}
