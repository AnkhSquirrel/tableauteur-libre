# Sources

A source fills a panel from one resource. `config.js` lists each panel's sources by default preference; the
settings menu ("Sources") orders them and switches them off; the panel (`panel.js`, `loadPanel`) asks them in that
order, among those whose resource is installed, and shows the first that has something for the word. The header's
button asks the next one.

A source is an object:

| Field | What it is |
|---|---|
| `name` | Its name in the header, the footer and the "Sources" menu. Unique: the server stores the order by name. |
| `resource` | The id of the resource it reads (`tableauteur_libre/resources/catalog.py`). |
| `load(query)` | Resolves to the data to draw, or `null` if the resource has nothing for the word; rejects on an error. A `note` in the data is shown in the header ("maisons → maison"). `query`: `{ word, typed, info }`, where `word` is the word the panels show, `typed` what was typed, `info` the answer of `api/resolve`. It asks the local server only (`api.js`). |
| `render(data, query)` | The element to show in the panel's body. Builds DOM nodes (`util/ui.js`), never HTML text: what a resource contains is text, not markup. |
| `toc(data)` | Optional: the shortcuts above the panel (`toc.js`). |
| `link(query, data)` | Optional: the address of the word's page on the source's own site, for ↗ and the footer (CC BY-SA asks for a link to each page). |
| `off` | Optional, `true`: switched off until the user turns it on. For a source that goes on the network (a public API), which only does so while it is on. |

Every source is local. A source backed by a public API would be one more source with `off: true`, whose server
endpoint asks the API only while the source is switched on, and only when the user searches.
