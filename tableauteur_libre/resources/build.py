"""What every build shares: the downloads, the temporary database, the progress, and the `meta` table.

A builder (build_<id>.py) is a function `build(ctx)`. It asks for its files (`ctx.fetch`), reads them as streams,
and writes its tables into `ctx.db` in batches (`ctx.insert`): a dump is never loaded whole, so that a Raspberry Pi
with 1 GB of memory can build everything. It may return {"version": …} when the version is only known from the
data. The database is built as `<id>.sqlite3.tmp` and takes its name at the very end: a build that fails or is
cancelled leaves the previous version in use. Then the downloads are deleted, unless the settings keep them.
"""
from __future__ import annotations

import email.utils
import json
import os
import shutil
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

from tableauteur_libre import __version__
from tableauteur_libre.resources.download import Cancelled, DownloadError, fetch, verify

BATCH = 5000  # rows per executemany


class BuildError(Exception):
    """The data is not what the builder expects; the message is shown in the page, in French."""


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def replace(source, target, tries=10):
    """os.replace, tried again for a while on Windows, where a request may still have the old file open."""
    for attempt in range(tries):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == tries - 1:
                raise
            time.sleep(0.2)


class Context:
    """What a builder is given. `report(status, step, fraction, detail)` is called with each change of progress:
    status "downloading" or "building", the step in French, the fraction of the whole job done (0 to 1)."""

    def __init__(self, resource, folder, *, options, cancel, report, keep_downloads=False, fresh=False,
                 fetcher=fetch, fetch_options=None, manager=None):
        self.resource = resource
        self.manager = manager  # the jobs.Manager, to read the databases this one depends on (`dependency`)
        self.folder = Path(folder)  # <data>/resources
        self.downloads = self.folder / "downloads" / resource.id
        self.options = options
        self.cancel = cancel
        self.keep_downloads = keep_downloads
        self.files = {}  # file name -> what the server said of it (etag, last_modified, length), for `meta`
        self.db = None
        self._report = report
        self._fetcher = fetcher
        self._fetch_options = fetch_options or {}
        self.fraction = 0.0
        if fresh:
            self._drop_changing_downloads()

    def _drop_changing_downloads(self):
        """A new install or an update: the files kept from before that change upstream are fetched again. Those of a
        fixed version are kept, since their checksum is checked."""
        pinned = {f.name for f in self.resource.files if f.pinned}
        pinned |= {f.fallback.name for f in self.resource.files if f.fallback and f.fallback.pinned}
        if self.downloads.is_dir():
            for path in self.downloads.iterdir():
                if path.is_file() and path.name.split(".part")[0] not in pinned:
                    path.unlink()

    def check(self):
        """Raises Cancelled once the user has cancelled: call it often in long loops."""
        if self.cancel.is_set():
            raise Cancelled()

    def progress(self, fraction, step, status="building", detail=None):
        self.fraction = max(0.0, min(1.0, fraction))
        self._report(status, step, self.fraction, detail)

    def fetch(self, file, span=(0.0, 0.0), step=None, quiet=False, **options):
        """The path of `file`, downloaded unless it is already here (checked); its fallback is tried if it fails.
        `span`: the part of the job's progress this download covers. `quiet`: one of many small files (Gutenberg's
        books), whose progress the builder reports itself and which `meta` does not list. Raises DownloadError or
        Cancelled."""
        step = step or f"Téléchargement de {file.name}"
        start, end = span
        candidates = [file] + ([file.fallback] if file.fallback else [])
        errors = []
        for candidate in candidates:
            dest = self.downloads / candidate.name
            if dest.exists() and candidate.pinned:
                if verify(dest, candidate.size, candidate.sha256, candidate.md5, self.cancel) is None:
                    if not quiet:
                        self.files[candidate.name] = self._kept_info(candidate)
                        self.progress(end, step, "downloading")
                    return dest
                dest.unlink()
            elif dest.exists():  # a file that changes, downloaded by an earlier attempt of this job
                if not quiet:
                    self.files[candidate.name] = self._kept_info(candidate)
                    self.progress(end, step, "downloading")
                return dest

            def on_progress(done, total, size=candidate.size):
                whole = total or size
                share = min(done / whole, 1.0) if whole else 0.0
                self.progress(start + (end - start) * share, step, "downloading", {"done": done, "total": total or size})

            try:
                info = self._fetcher(
                    candidate.url, dest, size=candidate.size if candidate.pinned else None, sha256=candidate.sha256,
                    md5=candidate.md5, cancel=self.cancel, progress=None if quiet else on_progress,
                    interval=self.resource.interval, **{**self._fetch_options, **options})
            except DownloadError as err:
                errors.append(str(err))
                continue
            if not quiet:
                self.files[candidate.name] = info
                self._write_kept_info(candidate, info)
            return dest
        raise DownloadError(" ; puis ".join(errors))

    # What the server said of a file, beside it, so a kept file still has it for `meta` (update checks compare it).
    def _info_path(self, file):
        return self.downloads / (file.name + ".info.json")

    def _write_kept_info(self, file, info):
        try:
            self._info_path(file).write_text(json.dumps(info), encoding="utf-8")
        except OSError:
            pass

    def _kept_info(self, file):
        try:
            return json.loads(self._info_path(file).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"url": file.url, "length": file.size}

    def dependency(self, rid):
        """A read-only connection to the database of an installed resource this one depends on (Lexique)."""
        path = database_path(self.folder, rid)
        if not path.is_file():
            raise BuildError(f"La ressource {rid} n'est pas installée.")
        return open_ro(path)

    def done_with(self, path):
        """A file read whole by a builder that streams its files: deleted now, unless the settings keep them."""
        if not self.keep_downloads:
            path = Path(path)
            for p in (path, path.with_name(path.name + ".info.json")):
                try:
                    p.unlink()
                except FileNotFoundError:
                    pass

    def insert(self, sql, rows, batch=BATCH):
        """Runs `sql` for each row of the iterable `rows`, in batches; returns how many."""
        count = 0
        chunk = []
        for row in rows:
            chunk.append(row)
            if len(chunk) >= batch:
                self.check()
                self.db.executemany(sql, chunk)
                count += len(chunk)
                chunk = []
        if chunk:
            self.db.executemany(sql, chunk)
            count += len(chunk)
        return count


def database_path(folder, resource_id):
    return Path(folder) / f"{resource_id}.sqlite3"


def leftovers(folder, resource_id):
    """What a build stopped without cleaning up (the server killed, the machine turned off) leaves: the database it
    was writing, and its journal. Never reused: each build starts from an empty database."""
    temp = Path(folder) / f"{resource_id}.sqlite3.tmp"
    return temp, temp.with_name(temp.name + "-journal")


def write_meta(db, resource, ctx, extra):
    licence = resource.licence
    values = {
        "id": resource.id,
        "name": resource.name,
        "homepage": resource.homepage,
        "licence": licence.name,
        "licence_spdx": licence.spdx,
        "licence_url": licence.url,
        "attribution": resource.attribution,
        "cite": resource.cite,
        "version": extra.get("version") or resource.version,
        "built": now_iso(),
        "changes": resource.changes,
        "format": str(resource.format),
        "options": json.dumps(ctx.options, ensure_ascii=False),
        "files": json.dumps(ctx.files, ensure_ascii=False),
        "app": f"Tableauteur Libre {__version__}",
        **{k: str(v) for k, v in extra.items() if k != "version"},
    }
    db.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
    db.executemany("INSERT INTO meta VALUES (?, ?)", values.items())


def run(resource, builder, ctx):
    """Builds `resource` with `builder` into its database, replacing the old one only on success."""
    final = database_path(ctx.folder, resource.id)
    temp = leftovers(ctx.folder, resource.id)[0]
    for leftover in leftovers(ctx.folder, resource.id):
        if leftover.exists():
            leftover.unlink()
    ctx.db = sqlite3.connect(str(temp))
    try:
        ctx.db.execute("PRAGMA journal_mode=OFF")
        ctx.db.execute("PRAGMA synchronous=OFF")
        extra = builder(ctx) or {}
        ctx.check()
        ctx.progress(0.99, "Finalisation")
        write_meta(ctx.db, resource, ctx, extra)
        ctx.db.commit()
        ctx.db.execute("ANALYZE")
        ctx.db.close()
        replace(temp, final)
    except BaseException:
        ctx.db.close()
        try:
            temp.unlink()
        except FileNotFoundError:
            pass
        raise
    finally:
        ctx.db = None
    if not ctx.keep_downloads:
        shutil.rmtree(ctx.downloads, ignore_errors=True)
    ctx.progress(1.0, "Installée")


def last_modified(info):
    """The date the server gave the file, as YYYY-MM-DD, or ""."""
    try:
        return email.utils.parsedate_to_datetime(info["last_modified"]).date().isoformat()
    except (KeyError, TypeError, ValueError):
        return ""


def fts_kind():
    """"fts5", else "fts4", the full-text index this SQLite offers; BuildError if neither."""
    probe = sqlite3.connect(":memory:")
    try:
        for kind in ("fts5", "fts4"):
            try:
                create_index(probe, kind, "t")
                return kind
            except sqlite3.OperationalError:
                continue
    finally:
        probe.close()
    raise BuildError("Cette version de SQLite n'a pas d'index plein texte (FTS5 ou FTS4).")


def create_index(db, kind, table):
    """A full-text table `table` of one column, `text`. Accents count, so that "été" and "ete" differ."""
    if kind == "fts5":
        db.execute(f"CREATE VIRTUAL TABLE {table} USING fts5(text, tokenize='unicode61 remove_diacritics 0')")
    else:
        db.execute(f"CREATE VIRTUAL TABLE {table} USING fts4(text, tokenize=unicode61 'remove_diacritics=0')")


def optimize_index(db, kind, table):
    """Merges an FTS5 index into one b-tree: smaller and faster to search. FTS4 is left as it is."""
    if kind == "fts5":
        db.execute(f"INSERT INTO {table} ({table}) VALUES ('optimize')")


def open_ro(path):
    """A read-only connection: a lookup can never change a resource. Raises sqlite3.Error."""
    return sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True, check_same_thread=False)


def read_meta(path):
    """The `meta` table of an installed database, {} if it cannot be read."""
    try:
        db = open_ro(path)
        try:
            return dict(db.execute("SELECT key, value FROM meta"))
        finally:
            db.close()
    except sqlite3.Error:
        return {}


__all__ = ["BuildError", "Cancelled", "Context", "DownloadError", "create_index", "database_path", "fts_kind",
           "last_modified", "open_ro", "optimize_index", "read_meta", "run"]
