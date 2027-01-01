"""Loopback-only dashboard HTTP adapter; no external assets or serial writes (MIT)."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets


def make_server(session, port=8765, *, assets=None):
    token = secrets.token_hex(24)
    assets = assets or Path(__file__).parent/"web"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, payload, content_type="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers(); self.wfile.write(payload)

        def do_GET(self):
            if self.headers.get("Host") not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"):
                self.send(403, b'{}'); return
            if self.path == "/api/state":
                value = session.snapshot()
                value["marker_token"] = token
                self.send(200, json.dumps(value, allow_nan=False).encode())
            elif self.path in ("/", "/app.js", "/style.css"):
                name = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}[self.path]
                mime = {"/": "text/html; charset=utf-8", "/app.js": "text/javascript", "/style.css": "text/css"}[self.path]
                self.send(200, (assets/name).read_bytes(), mime)
            else:
                self.send(404, b'{}')

        def do_POST(self):
            if self.path != "/api/marker" or self.headers.get("X-Marker-Token") != token:
                self.send(403, b'{"error":"Invalid marker request"}'); return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 1024:
                    raise ValueError("Invalid marker size")
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict) or set(body) != {"scene", "edge"}:
                    raise ValueError("Invalid marker fields")
                row = session.mark(body["scene"], body["edge"])
                self.send(200, json.dumps(row).encode())
            except (ValueError, OSError, TypeError) as error:
                self.send(400, json.dumps({"error": str(error)}).encode())

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
