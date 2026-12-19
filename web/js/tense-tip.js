// The "?" badge on the current tense of a panel's shortcuts (toc.js), and its bubble (tip.js) that says when to
// use that tense (tenses.js): one pair per panel, made on first use. The bubble takes the mood's colour.
import { tenseBody } from "./advice-body.js";
import { moodLabel, usageOf } from "./tenses.js";
import { hideTip, makeTip } from "./tip.js";
import { el } from "./util/ui.js";

const infos = new WeakMap();  // panel -> its badge and bubble

function info(p) {
  if (!infos.has(p)) infos.set(p, makeTip("toc-info", "Emplois de ce temps"));
  return infos.get(p);
}

export function hideTenseTip(p) {
  const i = infos.get(p);
  if (!i) return;
  hideTip(i);
  i.badge.remove();
}

// Puts the badge on `shortcut`, the button of the tense `tense` of the mood `mood` (the shortcuts' ids), and fills
// its bubble with that tense's uses; no badge for a tense without them.
export function showTenseBadge(p, shortcut, mood, tense) {
  const i = info(p);
  hideTip(i);
  const usage = usageOf(mood, tense);
  if (!usage) { i.badge.remove(); return; }
  shortcut.after(i.badge);
  i.tip.dataset.mood = mood;
  i.tip.replaceChildren(el("div", "tip-title", `${moodLabel(mood)} · ${usage.label.toLowerCase()}`),
    ...tenseBody(usage));
}
