// The "Sources" list of the settings menu, for each panel with several sources: which ones to use, and in
// which order (order.js). It applies once the menu closes (app.js), not at each step.
import { CHOICES, chooseOrder } from "./order.js";
import { button, el } from "./util/ui.js";

// `say(text)` shows a message in the list. Returns the function that shows the order in use: the one
// read at start-up, with the choices made here since (order.js).
export function setupSources(say) {
  const end = document.getElementById("sources-msg");  // the groups go before it
  if (!CHOICES.length) end.before(el("p", "source-none", "Aucun panneau n'a plusieurs sources pour l'instant."));
  const lists = new Map();  // choice -> its <ol>
  for (const choice of CHOICES) {
    const group = el("div", "source-group");
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", `Sources de ${choice.src.title}`);
    const list = el("ol");
    lists.set(choice, list);
    group.append(el("div", "source-title", choice.src.title), list);
    end.before(group);
  }

  const draw = choice => lists.get(choice).replaceChildren(...choice.all.map((source, i) => row(choice, source, i)));
  const drawAll = () => CHOICES.forEach(draw);

  // Shows the change at once, with the focus on the same control of the same source.
  async function change(choice, order, name, control) {
    const saved = chooseOrder(choice, order);
    draw(choice);
    const at = [...lists.get(choice).children].find(li => li.dataset.name === name);
    (at.querySelector(`.${control}:enabled`) || at.querySelector("button:enabled")).focus();
    try {
      await saved;
      say("");
    } catch (err) {
      say(err.message);
      drawAll();
    }
  }

  function row(choice, source, i) {
    const { all, src: { used } } = choice;
    const on = used.includes(source);
    const li = el("li", on ? "" : "source-off");
    li.dataset.name = source.name;

    const box = el("input", "source-use");
    box.type = "checkbox";
    box.autocomplete = "off";
    box.checked = on;
    box.disabled = on && used.length === 1;  // one must remain
    box.addEventListener("change", () =>
      change(choice, { all, used: all.filter(s => s === source ? box.checked : used.includes(s)) }, source.name, "source-use"));
    const label = el("label");
    label.append(box, source.name);
    if (source.off) label.title = "Interroge un site : désactivée par défaut, la recherche reste alors sur cette machine.";

    const arrow = (className, text, name, step) => {
      const b = button(className, text, () => {
        const moved = [...all];
        [moved[i], moved[i + step]] = [moved[i + step], moved[i]];
        change(choice, { all: moved, used: moved.filter(s => used.includes(s)) }, source.name, className);
      });
      b.setAttribute("aria-label", `${name} ${source.name}`);
      b.disabled = !all[i + step];
      return b;
    };
    li.append(label, arrow("source-up", "↑", "Monter", -1), arrow("source-down", "↓", "Descendre", 1));
    return li;
  }

  drawAll();
  return drawAll;
}
