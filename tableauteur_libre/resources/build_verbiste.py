"""Builds Verbiste 0.1.49 (two XML files in its source tarball: data/verbs-fr.xml, data/conjugation-fr.xml) into
verbiste.sqlite3.

Tables:
- verbs: each verb, its key (text.plain), its template, and whether it begins with an aspirate h ("je hais").
- templates: each conjugation template ("aim:er": the ending after the colon is replaced by the forms) as JSON:
  {mood: {tense: [[forms of a person], …]}}; an empty person is a form the verb does not have ("il pleut").

The compound tenses, the passive and the pronominal verbs are built when a verb is asked (lookup/conjugation.py).
"""
import json
import tarfile
import xml.etree.ElementTree as ET

from tableauteur_libre.resources.build import BuildError
from tableauteur_libre.text import plain

VERBS = "verbiste-0.1.49/data/verbs-fr.xml"
TEMPLATES = "verbiste-0.1.49/data/conjugation-fr.xml"

SCHEMA = """
CREATE TABLE verbs (key TEXT PRIMARY KEY, verb TEXT NOT NULL, template TEXT NOT NULL,
                    aspirate_h INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE templates (name TEXT PRIMARY KEY, data TEXT NOT NULL) WITHOUT ROWID;
"""


def read_member(archive, name):
    try:
        member = archive.getmember(name)
    except KeyError:
        raise BuildError(f"Fichier absent de l'archive de Verbiste : {name}") from None
    if not member.isfile() or member.size > 50_000_000:
        raise BuildError(f"Fichier inattendu dans l'archive de Verbiste : {name}")
    return archive.extractfile(member)


def templates_of(root):
    """name -> {mood: {tense: [[forms], …]}} from conjugation-fr.xml."""
    out = {}
    for template in root.iter("template"):
        moods = {}
        for mood in template:
            moods[mood.tag] = {tense.tag: [[(i.text or "").strip() for i in p.iter("i") if (i.text or "").strip()]
                                           for p in tense.iter("p")] for tense in mood}
        out[template.get("name")] = moods
    return out


def verbs_of(root):
    for v in root.iter("v"):
        infinitive, template = v.findtext("i"), v.findtext("t")
        if infinitive and template:
            yield infinitive.strip(), template.strip(), v.find("aspirate-h") is not None


def build(ctx):
    db = ctx.db
    db.executescript(SCHEMA)
    path = ctx.fetch(ctx.resource.files[0], span=(0.0, 0.5), step="Téléchargement de Verbiste")
    ctx.progress(0.55, "Lecture des modèles de conjugaison")
    try:
        with tarfile.open(path, "r:gz") as archive:
            templates = templates_of(ET.parse(read_member(archive, TEMPLATES)).getroot())
            verbs = list(verbs_of(ET.parse(read_member(archive, VERBS)).getroot()))
    except (tarfile.TarError, ET.ParseError, OSError) as err:
        raise BuildError(f"Archive de Verbiste illisible : {err}") from err
    missing = sorted({t for _, t, _ in verbs if t not in templates})
    if missing:
        raise BuildError("Modèles de conjugaison absents : " + ", ".join(missing[:5]))
    if not verbs:
        raise BuildError("Aucun verbe dans l'archive de Verbiste.")
    ctx.progress(0.8, "Écriture des verbes")
    db.executemany("INSERT INTO templates VALUES (?, ?)",
                   [(name, json.dumps(data, ensure_ascii=False)) for name, data in templates.items()])
    ctx.insert("INSERT OR IGNORE INTO verbs VALUES (?, ?, ?, ?)",
               ((plain(v), v, t, int(h)) for v, t, h in verbs))
    return {"verbs": len(verbs), "templates": len(templates)}
