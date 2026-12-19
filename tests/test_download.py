"""The downloader, against a local server (fileserver.py) serving files written here: never the network."""
import hashlib
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fileserver import FileServer  # noqa: E402

from tableauteur_libre.config import USER_AGENT  # noqa: E402
from tableauteur_libre.resources import download  # noqa: E402
from tableauteur_libre.resources.download import Cancelled, DownloadError, fetch, head  # noqa: E402

DATA = bytes(range(256)) * 400  # 100 kB, made up for the tests


class Downloads(unittest.TestCase):
    def setUp(self):
        self.server = FileServer()
        self.addCleanup(self.server.close)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dest = Path(folder.name) / "file.bin"
        self.part = Path(folder.name) / "file.bin.part"

    def fetch(self, path="/file.bin", **options):
        return fetch(self.server.url(path), self.dest, backoff=0.01, **options)

    def test_downloads_checks_and_names_the_app(self):
        sha = self.server.add("/file.bin", DATA)
        info = self.fetch(size=len(DATA), sha256=sha)
        self.assertEqual(self.dest.read_bytes(), DATA)
        self.assertFalse(self.part.exists())
        self.assertEqual(info["length"], len(DATA))
        self.assertTrue(info["etag"])
        headers = self.server.gets("/file.bin")[0]
        self.assertEqual(headers["User-Agent"], USER_AGENT)
        self.assertIn("TableauteurLibre/", USER_AGENT)
        self.assertIn("github.com", USER_AGENT)

    def test_md5(self):
        self.server.add("/file.bin", DATA)
        self.fetch(size=len(DATA), md5=hashlib.md5(DATA).hexdigest())
        self.assertEqual(self.dest.read_bytes(), DATA)

    def test_resumes_after_a_cut(self):
        sha = self.server.add("/file.bin", DATA)
        self.server.cuts["/file.bin"] = 30_000
        self.fetch(size=len(DATA), sha256=sha)
        self.assertEqual(self.dest.read_bytes(), DATA)
        first, second = self.server.gets("/file.bin")
        self.assertNotIn("Range", first)
        self.assertEqual(second["Range"], "bytes=30000-")
        self.assertEqual(second["If-Range"], first.get("If-Range") or second["If-Range"])

    def test_resumes_a_part_left_by_an_earlier_run(self):
        self.server.add("/file.bin", DATA, etag='"v1"')
        self.part.write_bytes(DATA[:1000])
        Path(str(self.part) + ".json").write_text(json.dumps({"url": self.server.url("/file.bin"), "etag": '"v1"'}))
        self.fetch()
        self.assertEqual(self.dest.read_bytes(), DATA)
        asked = self.server.gets("/file.bin")[0]
        self.assertEqual((asked["Range"], asked["If-Range"]), ("bytes=1000-", '"v1"'))

    def test_a_new_version_restarts_from_the_start(self):
        self.server.add("/file.bin", DATA, etag='"v2"')
        self.part.write_bytes(b"x" * 1000)  # of version 1
        Path(str(self.part) + ".json").write_text(json.dumps({"url": self.server.url("/file.bin"), "etag": '"v1"'}))
        info = self.fetch()
        self.assertEqual(self.dest.read_bytes(), DATA)
        self.assertEqual(info["etag"], '"v2"')

    def test_a_part_already_whole(self):
        sha = self.server.add("/file.bin", DATA, etag='"v1"')
        self.part.write_bytes(DATA)
        Path(str(self.part) + ".json").write_text(json.dumps({"url": self.server.url("/file.bin"), "etag": '"v1"'}))
        self.fetch(size=len(DATA), sha256=sha)
        self.assertEqual(self.dest.read_bytes(), DATA)

    def test_wrong_checksum(self):
        self.server.add("/file.bin", DATA)
        with self.assertRaisesRegex(DownloadError, "somme de contrôle"):
            self.fetch(size=len(DATA), sha256="0" * 64)
        self.assertFalse(self.dest.exists())
        self.assertFalse(self.part.exists())

    def test_wrong_size(self):
        sha = self.server.add("/file.bin", DATA)
        with self.assertRaisesRegex(DownloadError, "octets"):
            self.fetch(size=len(DATA) + 1, sha256=sha)
        self.assertFalse(self.dest.exists())

    def test_retries_with_backoff(self):
        self.server.add("/file.bin", DATA)
        self.server.failures["/file.bin"] = 2
        self.fetch()
        self.assertEqual(self.dest.read_bytes(), DATA)
        self.assertEqual(len(self.server.gets("/file.bin")), 3)

    def test_gives_up_after_the_last_try(self):
        self.server.add("/file.bin", DATA)
        self.server.failures["/file.bin"] = 10
        with self.assertRaisesRegex(DownloadError, "503"):
            self.fetch(tries=3)
        self.assertEqual(len(self.server.gets("/file.bin")), 3)

    def test_missing_file_is_not_retried(self):
        with self.assertRaisesRegex(DownloadError, "404"):
            self.fetch("/missing.bin")
        self.assertEqual(len(self.server.requests), 1)

    def test_cancel_keeps_the_part(self):
        self.server.add("/file.bin", DATA)
        cancel = threading.Event()

        def progress(done, total):
            if done >= 64 * 1024:
                cancel.set()
        with self.assertRaises(Cancelled):
            self.fetch(cancel=cancel, progress=progress)
        self.assertFalse(self.dest.exists())
        self.assertTrue(self.part.exists())
        cancel.clear()
        self.fetch(cancel=cancel)  # resumes
        self.assertEqual(self.dest.read_bytes(), DATA)

    def test_waits_between_requests_to_a_site(self):
        self.server.add("/a", b"a")
        self.server.add("/b", b"b")
        fetch(self.server.url("/a"), self.dest.with_name("a"), interval=0.3)
        started = time.monotonic()
        fetch(self.server.url("/b"), self.dest.with_name("b"), interval=0.3)
        self.assertGreaterEqual(time.monotonic() - started, 0.25)

    def test_head(self):
        self.server.add("/file.bin", DATA, etag='"v3"')
        info = head(self.server.url("/file.bin"))
        self.assertEqual(info, {"etag": '"v3"', "last_modified": "Sat, 19 Dec 2026 10:00:00 GMT", "length": len(DATA)})
        self.assertEqual(self.server.requests[0][0], "HEAD")
        with self.assertRaises(DownloadError):
            head(self.server.url("/missing"))

    def test_content_range(self):
        self.assertEqual(download._content_range("bytes 100-199/1000"), (100, 1000))
        self.assertEqual(download._content_range("bytes */1000"), (None, 1000))
        self.assertEqual(download._content_range(None), (None, None))


if __name__ == "__main__":
    unittest.main()
