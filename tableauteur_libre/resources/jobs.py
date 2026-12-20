"""The resource manager: installs, updates and deletes the resources, one at a time, in one background thread.

A job's state is kept in <data>/resources/state.json, so it survives a page reload and a restart: a job that was
running when the server stopped shows as "interrupted", and resumes on request. A resource is installed when its
database (<id>.sqlite3) is there; what it holds (version, date, options) is read from its `meta` table.

Job states: queued, downloading, building, then gone once installed; or error, cancelled, interrupted, which stay
until the job is resumed (retry, resume) or dropped (cancel). `cancel_all` stops and drops every job at once. The
network is used only by a job and by `check`, both started by the user.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import threading
import traceback
from pathlib import Path

from tableauteur_libre import __version__
from tableauteur_libre.config import REPOSITORY
from tableauteur_libre.disk import disk_size
from tableauteur_libre.resources import build
from tableauteur_libre.resources.catalog import CATALOG, PANELS
from tableauteur_libre.resources.download import Cancelled, DownloadError, fetch, head

RUNNING = ("downloading", "building")
STOPPED = ("error", "cancelled", "interrupted")


class Refused(Exception):
    """The request cannot be done as it stands (HTTP 409); the message says why, in French."""


class NoSpace(Refused):
    pass


class Unknown(Exception):
    """No such resource, or an option it does not take (HTTP 400)."""


def default_builders():
    """id -> build function, for the resources this version can build."""
    from tableauteur_libre.resources.builders import BUILDERS
    return BUILDERS


def _size_text(n):
    """53_200_000 -> "53,2 Mo", as the page writes sizes."""
    for unit in ("o", "ko", "Mo", "Go", "To"):
        if n < 1000 or unit == "To":
            text = str(int(n)) if unit == "o" else f"{n:.1f}".rstrip("0").rstrip(".")
            return f"{text.replace('.', ',')}\u00a0{unit}"
        n /= 1000


def _capital(text):
    return text[:1].upper() + text[1:]


class Manager:
    def __init__(self, data_dir, settings, *, catalog=CATALOG, builders=None, fetcher=fetch, header=head,
                 disk_usage=shutil.disk_usage, fetch_options=None, log=print):
        self.folder = Path(data_dir) / "resources"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.state_path = self.folder / "state.json"
        self.settings = settings
        self.catalog = {r.id: r for r in catalog}
        self.order = [r.id for r in catalog]
        self.builders = default_builders() if builders is None else builders
        self.fetcher = fetcher
        self.header = header
        self.disk_usage = disk_usage
        self.fetch_options = fetch_options or {}
        self.log = log
        self.lock = threading.Condition()
        self.jobs = {}  # id -> {status, step, fraction, detail, message, options, update, fresh}
        self.checks = {}  # id -> {checked, available, message}: the last update check
        self.queue = []  # ids waiting, in the catalog's order (Lexique first)
        self.current = None  # the id being installed
        self.cancel_event = None
        self.dropped = set()  # ids whose job is forgotten once it stops (cancel_all)
        self.batch = {}  # id -> weight, for the overall progress of the jobs started since the queue was empty
        self.batch_done = set()
        self._meta_cache = {}  # id -> ((mtime, size), meta)
        self._stopping = False
        self.thread = None
        self._load()

    # --- state.json -----------------------------------------------------------------------------------------

    def _load(self):
        try:
            saved = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        jobs = saved.get("jobs") if isinstance(saved, dict) else None
        for rid, job in (jobs or {}).items():
            if rid in self.catalog and isinstance(job, dict) and job.get("status") in ("queued", *RUNNING, *STOPPED):
                if job["status"] in ("queued", *RUNNING):
                    job = {**job, "status": "interrupted", "message": "Interrompu par l'arrêt du serveur."}
                self.jobs[rid] = {"status": job["status"], "message": job.get("message"),
                                  "options": job.get("options") or {}, "update": bool(job.get("update")),
                                  "fresh": False, "step": None, "fraction": job.get("fraction") or 0, "detail": None}
        checks = saved.get("checks") if isinstance(saved, dict) else None
        self.checks = {k: v for k, v in (checks or {}).items() if k in self.catalog and isinstance(v, dict)}
        self._save()

    def _save(self):
        """Writes state.json; called with the lock held, at each change of state (not of progress)."""
        jobs = {rid: {k: job[k] for k in ("status", "message", "options", "update", "fraction")}
                for rid, job in self.jobs.items()}
        temp = self.state_path.with_name(self.state_path.name + ".tmp")
        try:
            temp.write_text(json.dumps({"jobs": jobs, "checks": self.checks}, ensure_ascii=False), encoding="utf-8")
            os.replace(temp, self.state_path)
        except OSError as err:
            self.log(f"  ERREUR  ressources : {err}")

    # --- what is installed ----------------------------------------------------------------------------------

    def path(self, rid):
        """The database of `rid`, or None if it is not installed."""
        p = build.database_path(self.folder, rid)
        return p if p.is_file() else None

    def installed(self, rid):
        return self.path(rid) is not None

    def meta(self, rid):
        p = self.path(rid)
        if p is None:
            return {}
        stat = p.stat()
        key = (stat.st_mtime_ns, stat.st_size)
        cached = self._meta_cache.get(rid)
        if cached and cached[0] == key:
            return cached[1]
        meta = build.read_meta(p)
        self._meta_cache[rid] = (key, meta)
        return meta

    def _installed_info(self, rid):
        p = self.path(rid)
        if p is None:
            return None
        meta = self.meta(rid)
        try:
            options = json.loads(meta.get("options") or "{}")
        except ValueError:
            options = {}
        return {"version": meta.get("version") or "", "built": meta.get("built") or "", "size": disk_size(p),
                "options": options}

    # --- the page's view --------------------------------------------------------------------------------------

    def _public(self, res):
        lic = res.licence
        return {
            "id": res.id, "name": res.name, "description": res.description, "panels": list(res.panels),
            "homepage": res.homepage, "attribution": res.attribution, "cite": res.cite, "version": res.version,
            "licence": {"name": lic.name, "spdx": lic.spdx, "url": lic.url},
            "depends": list(res.depends), "recommended": res.recommended, "note": res.note,
            "available": res.id in self.builders,
            "options": [{"name": o.name, "label": o.label, "default": o.default, "help": o.help, "minimum": o.minimum,
                         "choices": [{"value": c.value, "label": c.label} for c in o.choices]} for o in res.options],
        }

    def snapshot(self):
        """GET /resources: the catalog, with each resource's state, and the disk's free space."""
        keep = bool(self.settings.get("keep_downloads"))
        with self.lock:
            resources = []
            for rid in self.order:
                res = self.catalog[rid]
                job = self.jobs.get(rid)
                resources.append({
                    **self._public(res),
                    "estimate": res.estimate(None, keep),
                    "installed": self._installed_info(rid),
                    "job": None if job is None else {k: job[k] for k in ("status", "step", "fraction", "detail", "message", "update")},
                    "check": self.checks.get(rid),
                })
            busy = bool(self.queue or self.current)
            overall = self._overall() if busy else None
        return {"panels": PANELS, "resources": resources, "busy": busy, "overall": overall,
                "free": self._free(), "keep_downloads": keep}

    def _overall(self):
        total = sum(self.batch.values()) or 1
        done = sum(w for rid, w in self.batch.items() if rid in self.batch_done)
        if self.current in self.batch and self.current not in self.batch_done:
            done += self.batch[self.current] * (self.jobs.get(self.current) or {}).get("fraction", 0)
        return round(done / total, 4)

    def _free(self):
        try:
            return self.disk_usage(self.folder).free
        except OSError:
            return None

    # --- installing -------------------------------------------------------------------------------------------

    def _options(self, rid, raw):
        res = self.catalog[rid]
        options = res.defaults()
        for name, value in (raw or {}).items():
            option = res.option(name)
            checked = option.check(value) if option else None
            if checked is None:
                raise Unknown(f"Option inconnue ou invalide pour {res.name} : {name}={value}")
            options[name] = checked
        return options

    def _plan(self, ids, raw_options):
        """[(id, options)] to queue for `ids`, their missing dependencies first, in the catalog's order. Those queued
        or running already are left out, as are those installed with the same options."""
        wanted = {}
        for rid in ids:
            if rid not in self.catalog:
                raise Unknown(f"Ressource inconnue : {rid}")
            wanted[rid] = self._options(rid, (raw_options or {}).get(rid))
            for dep in self.catalog[rid].depends:
                if dep not in wanted and not self.installed(dep):
                    wanted[dep] = self._options(dep, (raw_options or {}).get(dep))
        for rid in wanted:
            if rid not in self.builders:
                raise Refused(f"{self.catalog[rid].name} n'est pas encore disponible dans cette version.")
        busy = set(self.queue) | ({self.current} if self.current else set())
        plan = []
        for rid in self.order:
            if rid not in wanted or rid in busy:
                continue
            info = self._installed_info(rid)
            if info is not None and info["options"] == wanted[rid] and rid not in self.jobs:
                continue
            plan.append((rid, wanted[rid]))
        return plan

    def estimate(self, ids, raw_options=None):
        """What installing `ids` (with their dependencies) costs, and whether the disk has room: the confirmation
        of the page asks this before it installs. `downloads`: each one's download, for the categories' weights."""
        keep = bool(self.settings.get("keep_downloads"))
        with self.lock:
            plan = self._plan(ids, raw_options)
        totals = {"download": 0, "built": 0, "disk": 0}
        downloads = {}
        for rid, options in plan:
            e = self.catalog[rid].estimate(options, keep)
            downloads[rid] = e["download"]
            for k in totals:
                totals[k] += e[k]
        free = self._free()
        return {"ids": [rid for rid, _ in plan], **totals, "downloads": downloads, "free": free,
                "enough": free is None or totals["disk"] <= free}

    def install(self, ids, raw_options=None):
        """Queues `ids` and their missing dependencies; returns the ids queued. Raises NoSpace if the disk lacks
        room for them, Unknown for an unknown id or option."""
        keep = bool(self.settings.get("keep_downloads"))
        with self.lock:
            plan = self._plan(ids, raw_options)
            if not plan:
                return []
            need = sum(self.catalog[rid].estimate(o, keep)["disk"] for rid, o in plan)
            need += sum(self.catalog[rid].estimate(self.jobs[rid]["options"], keep)["disk"] for rid in self.queue)
            free = self._free()
            if free is not None and need > free:
                raise NoSpace(f"Il faut environ {_size_text(need)} d'espace libre ; il en reste {_size_text(free)}.")
            for rid, options in plan:
                self._enqueue(rid, options, fresh=True)
            self._save()
            self.lock.notify_all()
            return [rid for rid, _ in plan]

    def _enqueue(self, rid, options, fresh):
        self.jobs[rid] = {"status": "queued", "step": None, "fraction": 0, "detail": None, "message": None,
                          "options": options, "update": self.installed(rid), "fresh": fresh}
        self.queue.append(rid)
        self.queue.sort(key=self.order.index)
        if not self.current and len(self.queue) == 1:
            self.batch, self.batch_done = {}, set()
        self.batch[rid] = self.catalog[rid].minutes[0]
        self.batch_done.discard(rid)

    def action(self, rid, name):
        """cancel, retry, resume, update or check. Returns what the page shows after it."""
        if rid not in self.catalog:
            raise Unknown(f"Ressource inconnue : {rid}")
        if name == "check":
            return self.check(rid)
        with self.lock:
            job = self.jobs.get(rid)
            if name == "cancel":
                if job is None:
                    raise Refused("Rien à annuler.")
                if self.current == rid:
                    self.cancel_event.set()
                elif job["status"] == "queued":
                    self.queue.remove(rid)
                    self.batch.pop(rid, None)
                    job.update(status="cancelled", message="Annulé avant de commencer.")
                else:  # stopped: give it up, and what it had downloaded
                    self._forget(rid)
            elif name in ("retry", "resume"):
                if job is None or job["status"] not in STOPPED:
                    raise Refused("Rien à reprendre.")
                self._enqueue(rid, job["options"], fresh=False)
            elif name == "update":
                if not self.installed(rid):
                    raise Refused("Cette ressource n'est pas installée.")
                if job is not None and job["status"] not in STOPPED:
                    raise Refused("Une installation est déjà en cours.")
                self._enqueue(rid, self._installed_info(rid)["options"], fresh=True)
            else:
                raise Unknown(f"Action inconnue : {name}")
            self._save()
            self.lock.notify_all()
        return None

    def cancel_all(self):
        """Stops every installation: the one running, those waiting and those stopped. Each is forgotten, with
        what it had downloaded; the page is back to where it was before them. What is installed stays."""
        with self.lock:
            for rid in list(self.jobs):
                if rid == self.current:
                    self.dropped.add(rid)
                    self.cancel_event.set()
                    self.jobs[rid]["message"] = "Annulation…"
                else:
                    self._forget(rid)
            self.queue.clear()
            self._save()
            self.lock.notify_all()

    def _forget(self, rid):
        """Drops the job of `rid` (not running), with the database its build left half written if the server was
        stopped meanwhile, and its downloads unless the resource is installed: those are the ones the settings
        keep. Called with the lock held."""
        self.jobs.pop(rid, None)
        if rid in self.queue:
            self.queue.remove(rid)
        self.batch.pop(rid, None)
        for leftover in build.leftovers(self.folder, rid):
            try:
                leftover.unlink()
            except OSError:  # none, as a rule; or still open (Windows): the next build of it deletes it
                pass
        if not self.installed(rid):
            shutil.rmtree(self.folder / "downloads" / rid, ignore_errors=True)

    def check(self, rid):
        """Asks the resource's site whether its files have changed since they were installed (HEAD: ETag,
        Last-Modified, Content-Length). Only on the user's request."""
        res = self.catalog[rid]
        if not self.installed(rid):
            raise Refused("Cette ressource n'est pas installée.")
        try:
            known = json.loads(self.meta(rid).get("files") or "{}")
        except ValueError:
            known = {}
        changed, fixed_changed, errors = [], [], []
        for file in res.files:
            before = known.get(file.name) or (known.get(file.fallback.name) if file.fallback else None) or {}
            try:
                now = self.header(file.url)
            except DownloadError as err:
                errors.append(str(err))
                continue
            differs = any(now.get(k) and before.get(k) and now[k] != before[k] for k in ("etag", "last_modified"))
            if not differs and now.get("length") and before.get("length"):
                differs = now["length"] != before["length"]
            if differs:
                (fixed_changed if file.pinned else changed).append(file.name)
        if errors and not changed:
            check = {"available": False, "message": "Vérification impossible : " + errors[0]}
        elif changed:
            check = {"available": True, "message": "Une nouvelle version est disponible."}
        elif fixed_changed:
            check = {"available": False, "message": ("Le fichier a changé à la source : il faudra une nouvelle version "
                                                     "de Tableauteur Libre pour le prendre.")}
        else:
            check = {"available": False, "message": "La version installée est la dernière."}
        check["checked"] = build.now_iso()
        with self.lock:
            self.checks[rid] = check
            self._save()
        return check

    def remove(self, rid):
        """Deletes an installed resource, or what a stopped job had downloaded."""
        if rid not in self.catalog:
            raise Unknown(f"Ressource inconnue : {rid}")
        with self.lock:
            if self.current == rid or rid in self.queue:
                raise Refused("Annulez d'abord son installation.")
            users = [self.catalog[o].name for o in self.order
                     if rid in self.catalog[o].depends and (self.installed(o) or o in self.queue or o == self.current)]
            if users:
                raise Refused(f"{', '.join(users)} en {'dépendent' if len(users) > 1 else 'dépend'} : "
                              "supprimez-les d'abord.")
            db = build.database_path(self.folder, rid)
            for p in (db, *build.leftovers(self.folder, rid)):
                if p.exists():
                    try:
                        p.unlink()
                    except PermissionError as err:
                        raise Refused("Le fichier est en cours d'utilisation ; réessayez dans un instant.") from err
            shutil.rmtree(self.folder / "downloads" / rid, ignore_errors=True)
            self.jobs.pop(rid, None)
            self.checks.pop(rid, None)
            self._meta_cache.pop(rid, None)
            self._save()
        self.log(f"  Ressource {rid} : supprimée")

    # --- the worker -------------------------------------------------------------------------------------------

    def start(self):
        self.thread = threading.Thread(target=self._work, name="resources", daemon=True)
        self.thread.start()

    def stop(self, timeout=10):
        """For the tests: cancels the job running, and ends the worker."""
        with self.lock:
            self._stopping = True
            if self.cancel_event:
                self.cancel_event.set()
            self.lock.notify_all()
        if self.thread:
            self.thread.join(timeout)

    def wait_idle(self, timeout=30):
        """For the tests: waits until no job is queued or running."""
        with self.lock:
            return self.lock.wait_for(lambda: not self.queue and not self.current, timeout)

    def _report(self, rid, status, step, fraction, detail):
        with self.lock:
            job = self.jobs.get(rid)
            if job is None:
                return
            changed = job["status"] != status
            job.update(status=status, step=step, fraction=round(fraction, 4), detail=detail)
            if changed:
                self._save()

    def _work(self):
        while True:
            with self.lock:
                self.lock.wait_for(lambda: self.queue or self._stopping)
                if self._stopping:
                    return
                rid = self.queue.pop(0)
                job = self.jobs[rid]
                self.current = rid
                self.cancel_event = event = threading.Event()
                job.update(status="downloading", step="Préparation", fraction=0, detail=None, message=None)
                self._save()
            res = self.catalog[rid]
            self.log(f"  Ressource {rid} : installation…")
            outcome = None
            try:
                self._run(res, job, event)
            except Cancelled:
                outcome = ("cancelled", "Annulé.")
            except (DownloadError, build.BuildError) as err:
                outcome = ("error", _capital(str(err)))
            except sqlite3.Error as err:
                outcome = ("error", f"Erreur de la base SQLite : {err}")
            except OSError as err:
                outcome = ("error", f"Erreur d'écriture ({err.strerror or err}) : le disque est-il plein ?")
            except Exception as err:  # a bug, or data the builder did not expect: said, not hidden
                traceback.print_exc()
                outcome = ("error", f"Erreur inattendue : {err!r}")
            with self.lock:
                self.current = None
                self.cancel_event = None
                self.batch_done.add(rid)
                if outcome is None:
                    self.jobs.pop(rid, None)
                    self.checks.pop(rid, None)
                    self._meta_cache.pop(rid, None)
                else:
                    job.update(status=outcome[0], message=outcome[1], step=None, detail=None)
                if rid in self.dropped:  # cancel_all: forgotten, whatever came of it
                    self.dropped.discard(rid)
                    self._forget(rid)
                self._save()
                self.lock.notify_all()
            self.log(f"  Ressource {rid} : " + ("installée" if outcome is None else f"{outcome[0]} : {outcome[1]}"))

    def _run(self, res, job, event):
        for dep in res.depends:
            if not self.installed(dep):
                raise build.BuildError(f"{res.name} a besoin de {self.catalog[dep].name}, qui n'est pas installée.")
        builder = self.builders.get(res.id)
        if builder is None:
            raise build.BuildError("Cette version de Tableauteur Libre ne sait pas encore construire cette ressource.")
        ctx = build.Context(
            res, self.folder, options=job["options"], cancel=event,
            report=lambda status, step, fraction, detail: self._report(res.id, status, step, fraction, detail),
            keep_downloads=bool(self.settings.get("keep_downloads")), fresh=job.get("fresh", True),
            fetcher=self.fetcher, fetch_options=self.fetch_options, manager=self)
        build.run(res, builder, ctx)

    # --- sizes and credits -------------------------------------------------------------------------------------

    def sizes(self):
        """Bytes per resource (its database), and of the downloads kept or under way."""
        return {"resources": {rid: disk_size(build.database_path(self.folder, rid)) for rid in self.order
                              if self.installed(rid)},
                "downloads": disk_size(self.folder / "downloads")}

    def credits(self):
        """GET /credits: the app, then each installed resource as its `meta` table describes it."""
        resources = []
        for rid in self.order:
            if not self.installed(rid):
                continue
            meta = self.meta(rid)
            res = self.catalog[rid]
            resources.append({
                "id": rid, "name": meta.get("name") or res.name, "homepage": meta.get("homepage") or res.homepage,
                "attribution": meta.get("attribution") or res.attribution, "cite": meta.get("cite") or "",
                "licence": {"name": meta.get("licence") or res.licence.name,
                            "url": meta.get("licence_url") or res.licence.url},
                "version": meta.get("version") or "", "built": meta.get("built") or "", "changes": meta.get("changes") or "",
            })
        return {"app": {"name": "Tableauteur Libre", "version": __version__, "licence": "AGPL-3.0-or-later",
                        "licence_url": "https://www.gnu.org/licenses/agpl-3.0.html", "source": REPOSITORY},
                "resources": resources}
