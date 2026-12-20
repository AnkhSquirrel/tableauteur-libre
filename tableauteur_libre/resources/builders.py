"""The build function of each resource this version can install: id -> build(ctx) (see build.py)."""
from tableauteur_libre.resources import (build_gutenberg, build_lexique, build_ngram, build_tatoeba,
                                        build_thesaurus, build_verbiste, build_wiktionnaire, build_wolf)

BUILDERS = {
    "lexique": build_lexique.build,
    "wiktionnaire": build_wiktionnaire.build,
    "thesaurus": build_thesaurus.build,
    "wolf": build_wolf.build,
    "verbiste": build_verbiste.build,
    "gutenberg": build_gutenberg.build,
    "tatoeba": build_tatoeba.build,
    "ngram": build_ngram.build,
}
