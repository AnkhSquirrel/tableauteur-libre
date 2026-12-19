"""The build function of each resource this version can install: id -> build(ctx) (see build.py)."""
from tableauteur_libre.resources import build_lexique

BUILDERS = {
    "lexique": build_lexique.build,
}
