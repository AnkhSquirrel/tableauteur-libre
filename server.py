#!/usr/bin/env python3
"""Tableauteur Libre - a local page that shows a French word from several angles, from free data.

Run it from this folder:
    python3 server.py          (Windows: py server.py)
It opens http://127.0.0.1:8000 in your browser. Ctrl+C stops it.
`python3 -m tableauteur_libre` does the same. The code lives in the tableauteur_libre/
package and the page in web/. Standard library only, Python 3.8+.
"""
from tableauteur_libre.app import main

if __name__ == "__main__":
    main()
