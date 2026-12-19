"""Spelling helpers shared by the builders and the lookups (and mirrored in web/js/util/text.js)."""
import re

# Lexique writes "oe" for "œ". Only these beginnings are changed: "coexister", "moelle" or "poème" keep their
# two letters.
LIGATURES = ("boeuf", "choeur", "coelacanthe", "coeliaque", "coeur", "foet", "manoeuv",
             "moeurs", "noeud", "oecum", "oedip", "oedème", "oedémat", "oeil", "oenolog",
             "oenoph", "oenoth", "oesophag", "oestrog", "oeuf", "oeuv", "soeur", "voeu")
_LIGATURE = re.compile("|".join(LIGATURES))
_SPACES = re.compile(r"\s+")
_PRONOUN = re.compile(r"^(se\s+|s')", re.I)


def ligatures(word):
    """"coeur" -> "cœur", "soeurs" -> "sœurs"; "coexister" stays."""
    return _LIGATURE.sub(lambda m: m.group().replace("oe", "œ"), word)


def plain(word):
    """The key a spelling is found by: "cœur" and "coeur" are one word, as are the two apostrophes. Accents
    count: "été" and "ete" differ."""
    return word.replace("œ", "oe").replace("æ", "ae").replace("’", "'").replace("Œ", "OE")


def clean(raw):
    """What the user typed -> the word searched (as cleanWord in web/js/util/text.js)."""
    return _SPACES.sub(" ", (raw or "").replace("’", "'")).strip().lower()


def split_pronoun(word):
    """"se lever" -> ("se ", "lever"), "s'enfuir" -> ("s'", "enfuir"), "lever" -> ("", "lever")."""
    m = _PRONOUN.match(word)
    return (m.group(1), word[m.end():]) if m else ("", word)
