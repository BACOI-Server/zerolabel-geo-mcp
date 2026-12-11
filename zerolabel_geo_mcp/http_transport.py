"""Optional HTTP transport (Streamable-HTTP style, JSON responses).

Only needed for clients that cannot start a local process (for example a
ChatGPT connector pointed at a URL you host yourself). stdio is the default and
needs no port, no tunnel and no hosting.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import catalog, protocol

MAX_BODY = 1_000_000


class Handler(BaseHTTPRequestHandler):
    server_version = "zerolabel-geo-mcp/" + catalog.VERSION

    def _send(self, status: int, body: bytes, content_type: str = "application/json",
              extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept, Mcp-Session-Id")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS, DELETE")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204, b"")

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/health", "/healthz"):
            payload = json.dumps({"status": "ok", "name": catalog.SERVER_NAME,
                                  "version": catalog.VERSION,
                                  "tools": [tool["name"] for tool in _tools()]},
                                 ensure_ascii=False).encode("utf-8")
            self._send(200, payload)
            return
        if path in ("/", "/mcp"):
            # A GET stream is optional in the spec; this server only answers POSTs.
            self._send(405, b'{"error":"use POST with a JSON-RPC body"}',
                       extra={"Allow": "POST, OPTIONS"})
            return
        self._send(404, b'{"error":"not found"}')

    def do_DELETE(self):
        self._send(204, b"")

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path not in ("/", "/mcp"):
            self._send(404, b'{"error":"not found"}')
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            self._send(400, b'{"error":"missing or oversized body"}')
            return
        raw = self.rfile.read(length)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            self._send(400, b'{"error":"body must be utf-8"}')
            return
        out = protocol.handle_line(text)
        if out is None:
            self._send(202, b"")
            return
        self._send(200, out.encode("utf-8"))

    def log_message(self, fmt, *args):  # keep stdout clean, log to stderr
        protocol.log("http %s - %s" % (self.address_string(), fmt % args))


def _tools():
    from . import tools
    return tools.TOOLS


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    httpd = ThreadingHTTPServer((host, port), Handler)
    protocol.log("listening on http://%s:%d/mcp (POST JSON-RPC, GET /health)" % (host, port))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        protocol.log("stopping")
    finally:
        httpd.server_close()
