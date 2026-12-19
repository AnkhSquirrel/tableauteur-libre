// Builders for the page's own elements (panels, shortcuts, chart).

export function el(tag, className = "", text = "") {
  const e = document.createElement(tag);
  if (className) e.className = className;
  if (text) e.textContent = text;
  return e;
}

export function button(className, text, onClick) {
  const b = document.createElement("button");
  b.type = "button";
  if (className) b.className = className;
  if (text) b.textContent = text;
  if (onClick) b.addEventListener("click", onClick);
  return b;
}

// Buttons side by side, one of them pressed ("Romans | Tout"). `options`:
// [{ key, text, title? }]; onPick(key) is called on a click.
export function segmented(label, options, current, onPick) {
  const seg = el("span", "seg");
  seg.setAttribute("role", "group");
  seg.setAttribute("aria-label", label);
  const buttons = options.map(({ key, text, title }) => {
    const b = button("", text, () => { press(key); onPick(key); });
    if (title) b.title = title;
    return b;
  });
  const press = key => buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(options[i].key === key)));
  press(current);
  seg.append(...buttons);
  return seg;
}
