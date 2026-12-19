// The "Crédits" window (settings menu): Tableauteur Libre itself (its licence, the AGPL, and where its source code
// is), then every installed resource as its database describes it (GET /credits): authors, licence with a link,
// version and date, what was changed, the work to cite. CC BY and CC BY-SA ask for all of it.
import { getCredits } from "./api.js";
import { openManager } from "./resources.js";
import { button, el } from "./util/ui.js";

let box = null;

const link = (text, href) => {
  const a = el("a", "", text);
  a.href = href;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
};

function line(term, ...value) {
  const row = el("div", "cr-line");
  row.append(el("dt", "", term), el("dd"));
  row.lastChild.append(...value);
  return row;
}

function draw({ app, resources }) {
  const body = el("div", "cr-body");
  const about = el("section", "cr-app");
  const licence = el("p", "", "Un logiciel libre : vous pouvez l'utiliser, l'étudier, le modifier et le redistribuer "
    + "selon les termes de la ");
  licence.append(link("licence publique générale GNU Affero, version 3 ou ultérieure", app.licence_url),
    ". Qui fait tourner une version modifiée sur un serveur doit en offrir le code source à ses utilisateurs.");
  const source = el("p", "", "Code source : ");
  source.append(link(app.source, app.source));
  about.append(el("h3", "", `${app.name} ${app.version}`), licence, source);
  body.append(about);

  body.append(el("h3", "", "Ressources installées"));
  if (!resources.length) {
    const empty = el("p", "cr-empty", "Aucune ressource n'est installée. ");
    empty.append(button("cr-open", "Installer des ressources", () => { box.hidePopover(); openManager(); }));
    body.append(empty);
  }
  for (const r of resources) {
    const card = el("section", "cr-resource");
    const title = el("h4");
    title.append(link(r.name, r.homepage));
    const facts = el("dl");
    facts.append(line("Auteurs", r.attribution),
      line("Licence", link(r.licence.name, r.licence.url), ` — ${r.licence.summary}`));
    const date = r.built ? new Date(r.built).toLocaleDateString("fr-FR") : "";
    facts.append(line("Version", [r.version, date && `construite le ${date}`].filter(Boolean).join(", ")));
    if (r.changes) facts.append(line("Modifications", r.changes));
    if (r.cite) facts.append(line("À citer", r.cite));
    card.append(title, facts);
    body.append(card);
  }

  body.append(el("h3", "", "Domaine public"),
    el("p", "cr-note", "Les livres du Project Gutenberg ne sont gardés que si tous leurs auteurs sont morts depuis plus "
      + "de 70 ans (au plus tard en " + (new Date().getFullYear() - 71) + "), ce qui les met dans le domaine public en "
      + "France. Cette règle ne tient pas compte des prorogations de guerre, qui allongent la protection de certaines "
      + "œuvres : vous restez responsable de l'usage que vous faites des textes."),
    el("p", "cr-note", "Tableauteur Libre ne contient aucune donnée de ces ressources : chaque installation les "
      + "télécharge et les construit elle-même."));
  return body;
}

async function show() {
  const target = box.querySelector(".cr-target");
  target.replaceChildren(el("p", "", "Chargement…"));
  try {
    target.replaceChildren(draw(await getCredits()));
  } catch (err) {
    target.replaceChildren(el("p", "err", err.message));
  }
}

export function openCredits() {
  if (!box.matches(":popover-open")) box.showPopover();
}

export function setupCredits() {
  box = document.getElementById("credits-box");
  const head = el("div", "window-head");
  head.append(el("h2", "window-title", "Crédits"), button("window-close", "Fermer", () => box.hidePopover()));
  box.append(head, el("div", "cr-target"));
  box.addEventListener("toggle", e => {
    if (e.newState === "open") show();
  });
}
