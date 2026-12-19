"""The build function of each resource this version can install: id -> build(ctx) (see build.py)."""
from tableauteur_libre.resources import build_lexique, build_verbiste, build_wiktionnaire

BUILDERS = {
    "lexique": build_lexique.build,
    "wiktionnaire": build_wiktionnaire.build,
    "verbiste": build_verbiste.build,
}
