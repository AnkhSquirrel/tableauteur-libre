"""Command line entry point: start the server and open the browser.

Settings, each from the command line or else the environment:
    --host           TABLEAUTEUR_LIBRE_HOST           address to listen on (default 127.0.0.1;
                                                      0.0.0.0 to be reachable from other machines)
    --port           TABLEAUTEUR_LIBRE_PORT           first port to try (default 8000)
    --allowed-hosts  TABLEAUTEUR_LIBRE_ALLOWED_HOSTS  comma-separated host names the page may also
                                                      be reached by (local names always work), or *
                                                      for any
    --data           TABLEAUTEUR_LIBRE_DATA           folder of the resources, the history, the
                                                      number of searches of each word and the choices
                                                      made in the page (default: the user's data
                                                      folder, see datadir.py)
"""
import argparse
import errno
import os
import socket
import sqlite3
import sys
import threading
import webbrowser
from http.server import ThreadingHTTPServer

from tableauteur_libre.config import DEFAULT_ALLOWED_HOSTS, DEFAULT_HOST, DEFAULT_PORT, WEB_DIR
from tableauteur_libre.counts import SearchCounts
from tableauteur_libre.datadir import open_dir
from tableauteur_libre.handler import Handler
from tableauteur_libre.history import History
from tableauteur_libre.resources.jobs import Manager
from tableauteur_libre.settings import Settings
from tableauteur_libre.sources import SourceOrder

PORT_TRIES = 10  # if the port is taken, try the next ones
MAX_PORT = 65535
WILDCARD_HOSTS = ("", "0.0.0.0", "::")
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")


class Server6(ThreadingHTTPServer):
    address_family = socket.AF_INET6


def port_number(text):
    if not (text.isdecimal() and int(text) <= MAX_PORT):
        raise argparse.ArgumentTypeError(f"le port doit être un nombre entre 0 et {MAX_PORT}")
    return int(text)


def parse_args(argv=None):
    env = os.environ.get
    ap = argparse.ArgumentParser(
        description="Tableauteur Libre : un mot français sous plusieurs angles, à partir de données libres "
                    "installées sur cette machine.")
    ap.add_argument("--host", default=env("TABLEAUTEUR_LIBRE_HOST", DEFAULT_HOST),
                    help=f"adresse d'écoute ({DEFAULT_HOST} par défaut, 0.0.0.0 pour le réseau)")
    ap.add_argument("--port", type=port_number, default=env("TABLEAUTEUR_LIBRE_PORT", str(DEFAULT_PORT)),
                    help=f"premier port à essayer ({DEFAULT_PORT} par défaut)")
    ap.add_argument("--allowed-hosts", default=env("TABLEAUTEUR_LIBRE_ALLOWED_HOSTS", ""),
                    help="autres noms d'hôte acceptés, séparés par des virgules, ou * pour tous")
    ap.add_argument("--data", default=env("TABLEAUTEUR_LIBRE_DATA", ""),
                    help="dossier des ressources, de l'historique et des réglages (par défaut, le dossier de "
                         "données de l'utilisateur)")
    ap.add_argument("--no-browser", action="store_true", help="ne pas ouvrir le navigateur")
    return ap.parse_args(argv)


def allowed_hosts(spec, bind_host):
    """The set of accepted Host names, or None for any."""
    spec = spec.strip()
    if spec == "*":
        return None
    names = set(DEFAULT_ALLOWED_HOSTS) | {h.strip().lower() for h in spec.split(",") if h.strip()}
    if bind_host not in WILDCARD_HOSTS:
        names.add(bind_host.lower())
    return frozenset(names)


def open_counts(folder):
    """The number of searches of each word, in the data folder; None if it cannot be used."""
    try:
        return SearchCounts(folder)
    except sqlite3.Error as err:
        print(f"  Compte des recherches désactivé : {err}")
        return None


def bind(host, first_port):
    server_class = Server6 if ":" in host else ThreadingHTTPServer
    last_port = min(first_port + PORT_TRIES - 1, MAX_PORT)
    for port in range(first_port, last_port + 1):
        try:
            return server_class((host, port), Handler)
        except OSError as err:
            if err.errno not in (errno.EADDRINUSE, errno.EACCES):  # EACCES: port reserved by the system
                sys.exit(f"Impossible d'écouter sur {host} : {err}")
            last_error = err
    sys.exit(f"Aucun port libre entre {first_port} et {last_port} ({last_error}).")


def main(argv=None):
    sys.stdout.reconfigure(line_buffering=True)  # log lines show up at once, also under Docker
    args = parse_args(argv)
    if not (WEB_DIR / "index.html").exists():
        sys.exit(f"index.html introuvable dans {WEB_DIR}.")
    try:
        data = open_dir(args.data)
    except (OSError, RuntimeError) as err:  # RuntimeError: no home folder
        sys.exit(f"Dossier de données inutilisable : {err}")

    Handler.allowed_hosts = allowed_hosts(args.allowed_hosts, args.host)
    Handler.data = data
    Handler.counts = open_counts(data)
    Handler.history = History(data)
    Handler.sources = SourceOrder(data)
    Handler.settings = Settings(data)
    Handler.resources = Manager(data, Handler.settings)
    Handler.resources.start()
    httpd = bind(args.host, args.port)
    port = httpd.server_address[1]

    shown = "127.0.0.1" if args.host in WILDCARD_HOSTS else args.host
    url = f"http://{'[' + shown + ']' if ':' in shown else shown}:{port}/"
    print(f"Tableauteur Libre : {url}   (Ctrl+C pour arrêter)")
    print(f"  Données : {data}")
    if args.host in WILDCARD_HOSTS and not args.allowed_hosts.strip():
        print("  Accès depuis une autre machine : indiquez son nom d'hôte dans TABLEAUTEUR_LIBRE_ALLOWED_HOSTS"
              " (ou --allowed-hosts), sinon la page répondra « Hôte refusé ».")
    if not args.no_browser and args.host in LOOPBACK_HOSTS:
        threading.Timer(0.6, webbrowser.open, args=(url,)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêté.")
    finally:
        httpd.server_close()
