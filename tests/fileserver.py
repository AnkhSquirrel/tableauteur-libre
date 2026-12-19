"""A small local HTTP server for the downloader's tests: it serves files written by the tests, on 127.0.0.1 only,
and can misbehave on request (cut a download, fail, change a file's version). Nothing here goes on the network."""
import hashlib
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class FileServer:
    def __init__(self):
        self.files = {}  # path -> bytes
        self.etags = {}  # path -> ETag
        self.cuts = {}  # path -> bytes to send before closing the connection, once
        self.failures = {}  # path -> number of 503 answers still to give
        self.requests = []  # (method, path, headers) of each request received
        self.ranges = True  # whether Range is honoured
        server = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_HEAD(self):
                self.answer(body=False)

            def do_GET(self):
                self.answer(body=True)

            def answer(self, body):
                server.requests.append((self.command, self.path, dict(self.headers)))
                data = server.files.get(self.path)
                if data is None:
                    self.send_error(404)
                    return
                if server.failures.get(self.path):
                    server.failures[self.path] -= 1
                    self.send_response(503)
                    self.send_header("Retry-After", "0")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                etag = server.etags.get(self.path) or '"' + hashlib.md5(data).hexdigest() + '"'
                start = 0
                asked = self.headers.get("Range")
                same = self.headers.get("If-Range") in (None, etag)
                if asked and server.ranges and same:
                    start = int(asked.split("=")[1].split("-")[0])
                    if start >= len(data):
                        self.send_response(416)
                        self.send_header("Content-Range", f"bytes */{len(data)}")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    self.send_response(206)
                    self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
                else:
                    self.send_response(200)
                part = data[start:]
                self.send_header("Content-Length", str(len(part)))
                self.send_header("ETag", etag)
                self.send_header("Last-Modified", "Sat, 19 Dec 2026 10:00:00 GMT")
                self.end_headers()
                if not body:
                    return
                cut = server.cuts.pop(self.path, None)
                if cut is not None:
                    self.wfile.write(part[:cut])
                    self.wfile.flush()
                    self.close_connection = True
                    return
                self.wfile.write(part)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        self.thread.start()

    def url(self, path):
        return f"http://127.0.0.1:{self.httpd.server_address[1]}{path}"

    def add(self, path, data, etag=None):
        """Serves `data` at `path`; returns its sha256."""
        self.files[path] = data
        if etag:
            self.etags[path] = etag
        return hashlib.sha256(data).hexdigest()

    def gets(self, path):
        return [h for m, p, h in self.requests if m == "GET" and p == path]

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()
