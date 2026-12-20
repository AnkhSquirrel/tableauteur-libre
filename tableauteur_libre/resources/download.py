"""Downloads of the resources' files: the only code that makes network requests, and only on the user's request.

A file streams to `<name>.part`. After a cut, the download resumes where it stopped (HTTP Range), if the server
still has the same version (If-Range, with the ETag or the date it gave). A failure is retried with a growing
delay. The file takes its name only once checked: its size, then its checksum when the catalog has one. Every
request names the app and its repository (USER_AGENT), and waits for the interval a site asks between two of them.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from tableauteur_libre.config import USER_AGENT

CHUNK = 64 * 1024
TRIES = 6  # attempts for one file; the delays between them: 1, 2, 4, 8, 16 s (× `backoff`)
TIMEOUT = 60  # seconds without data before a try fails
RETRY_AFTER_MAX = 120  # seconds: a longer wait asked by a server is cut to this


class Cancelled(Exception):
    """The user cancelled the job."""


class DownloadError(Exception):
    """A download failed for good; the message is shown in the page, in French."""


_turns = {}  # host -> time of the last request (monotonic)
_turns_lock = threading.Lock()


def _pause(seconds, cancel):
    if seconds <= 0:
        return
    if cancel is None:
        time.sleep(seconds)
    elif cancel.wait(seconds):
        raise Cancelled()


def _wait_turn(url, interval, cancel):
    """Waits until `interval` seconds have passed since the last request to the same host."""
    host = urlsplit(url).hostname or ""
    while True:
        with _turns_lock:
            wait = _turns.get(host, -1e9) + interval - time.monotonic()
            if wait <= 0:
                _turns[host] = time.monotonic()
                return
        _pause(wait, cancel)


def _request(url, method="GET", headers=None):
    return urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT, **(headers or {})})


def _digest(path, algorithm, cancel):
    h = hashlib.new(algorithm)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            h.update(chunk)
    return h.hexdigest()


def verify(path, size=None, sha256=None, md5=None, cancel=None):
    """None if the file at `path` has the size and checksums given (those that are not None), else why not."""
    actual = Path(path).stat().st_size
    if size is not None and actual != size:
        return f"taille inattendue ({actual} octets au lieu de {size})"
    for algorithm, expected in (("sha256", sha256), ("md5", md5)):
        if expected and _digest(path, algorithm, cancel) != expected.lower():
            return "somme de contrôle incorrecte : le fichier n'est pas la version attendue"
    return None


def _content_range(value):
    """"bytes 100-199/1000" -> (100, 1000); "bytes */1000" -> (None, 1000); total None if "*"."""
    try:
        unit, spec = value.split(" ", 1)
        span, total = spec.split("/", 1)
        start = None if span == "*" else int(span.split("-", 1)[0])
        return start, None if total == "*" else int(total)
    except (AttributeError, ValueError):
        return None, None


def _retry_delay(attempt, backoff, err=None):
    delay = backoff * 2 ** attempt
    if isinstance(err, urllib.error.HTTPError):
        try:
            delay = max(delay, min(float(err.headers.get("Retry-After", "")), RETRY_AFTER_MAX))
        except (TypeError, ValueError):
            pass
    return delay


def fetch(url, dest, *, size=None, sha256=None, md5=None, cancel=None, progress=None, interval=0.0,
          tries=TRIES, backoff=1.0, gzip=False, timeout=TIMEOUT):
    """Downloads `url` to `dest` and returns {url, etag, last_modified, length}.

    `size`, `sha256`, `md5`: checked once the file is whole (`size` only for a fixed version; otherwise the
    length the server announces is). `cancel`: a threading.Event; once set, raises Cancelled, and the `.part`
    stays to be resumed. `progress(done, total)`: bytes so far, and in all (None if not known). `gzip`: ask for
    the file compressed (a small text); it is then saved as sent, and never resumed. Raises DownloadError.
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    info_path = dest.with_name(dest.name + ".part.json")
    try:
        info = json.loads(info_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        info = {}
    if info.get("url") != url or gzip:  # another file, or one that cannot be resumed
        info = {}
        _unlink(part)
    attempt = 0
    restarts = 0
    total = None
    while True:
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        offset = part.stat().st_size if part.exists() else 0
        validator = info.get("etag") or info.get("last_modified")
        if offset and not validator and not (sha256 or md5):
            offset = 0  # nothing to tell whether the part is of the same version
        headers = {"Accept-Encoding": "gzip" if gzip else "identity"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
            if validator:
                headers["If-Range"] = validator
        _wait_turn(url, interval, cancel)
        try:
            with urllib.request.urlopen(_request(url, headers=headers), timeout=timeout) as res:
                if res.status == 206:
                    start, total = _content_range(res.headers.get("Content-Range"))
                    if start != offset:  # not the part asked for: start again
                        _unlink(part)
                        restarts += 1
                        if restarts > 2:
                            raise DownloadError("le serveur ne reprend pas le téléchargement là où il s'était arrêté")
                        continue
                    mode = "ab"
                else:  # 200: the whole file, from the start (a new version, if it changed)
                    offset, mode = 0, "wb"
                    length = res.headers.get("Content-Length")
                    total = int(length) if length and length.isdigit() and not res.headers.get("Content-Encoding") else None
                info = {"url": url, "etag": res.headers.get("ETag"), "last_modified": res.headers.get("Last-Modified")}
                _write_json(info_path, info)
                if size is not None and total is not None and total != size and (sha256 or md5):
                    raise DownloadError(f"le serveur annonce {total} octets au lieu de {size} : le fichier a changé")
                done = offset
                with open(part, mode) as out:
                    while True:
                        chunk = res.read(CHUNK)
                        if not chunk:
                            break
                        if cancel is not None and cancel.is_set():
                            raise Cancelled()
                        try:
                            out.write(chunk)
                        except OSError as err:
                            raise DownloadError(f"écriture impossible ({err.strerror or err}) : le disque est-il plein ?") from err
                        done += len(chunk)
                        if progress:
                            progress(done, total)
                if total is not None and done < total:
                    raise http.client.IncompleteRead(b"", total - done)
        except urllib.error.HTTPError as err:
            err.close()
            if err.code == 416 and offset:  # asked past the end: the part may be whole already
                _, whole = _content_range(err.headers.get("Content-Range"))
                if offset in (whole, size):
                    total = offset
                    break
                _unlink(part)
                info = {}
            elif err.code not in (408, 425, 429) and err.code < 500:
                raise DownloadError(f"le serveur a répondu {err.code} ({err.reason}) pour {url}") from err
            attempt += 1
            if attempt >= tries:
                raise DownloadError(f"le serveur a répondu {err.code} ({err.reason}) {tries} fois pour {url}") from err
            _pause(_retry_delay(attempt - 1, backoff, err), cancel)
        except (urllib.error.URLError, http.client.HTTPException, OSError) as err:
            attempt += 1
            if attempt >= tries:
                reason = getattr(err, "reason", None) or err
                raise DownloadError(f"téléchargement impossible après {tries} essais : {reason}") from err
            _pause(_retry_delay(attempt - 1, backoff), cancel)
        else:
            break
    problem = verify(part, size if (sha256 or md5) else None, sha256, md5, cancel)
    if problem is None and total is not None and part.stat().st_size != total:
        problem = f"taille inattendue ({part.stat().st_size} octets au lieu de {total})"
    if problem:
        _unlink(part)
        _unlink(info_path)
        raise DownloadError(problem)
    os.replace(part, dest)
    _unlink(info_path)
    return {"url": url, "etag": info.get("etag"), "last_modified": info.get("last_modified"),
            "length": dest.stat().st_size}


def head(url, timeout=20):
    """What the server says of the file now, without downloading it: {etag, last_modified, length}.
    Raises DownloadError."""
    try:
        try:
            res = urllib.request.urlopen(_request(url, "HEAD"), timeout=timeout)
        except urllib.error.HTTPError as err:
            err.close()
            if err.code not in (403, 405, 501):
                raise
            # No HEAD here: the first byte only, its Content-Range gives the length.
            res = urllib.request.urlopen(_request(url, headers={"Range": "bytes=0-0"}), timeout=timeout)
        with res:
            length = res.headers.get("Content-Length")
            if res.status == 206:
                length = _content_range(res.headers.get("Content-Range"))[1]
            return {"etag": res.headers.get("ETag"), "last_modified": res.headers.get("Last-Modified"),
                    "length": int(length) if length is not None and str(length).isdigit() else None}
    except urllib.error.HTTPError as err:
        err.close()
        raise DownloadError(f"le serveur a répondu {err.code} ({err.reason}) pour {url}") from err
    except (urllib.error.URLError, http.client.HTTPException, OSError) as err:
        raise DownloadError(f"pas de réponse de {urlsplit(url).hostname} : {getattr(err, 'reason', None) or err}") from err


def _unlink(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass



def _write_json(path, value):
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value), encoding="utf-8")
    os.replace(temp, path)
