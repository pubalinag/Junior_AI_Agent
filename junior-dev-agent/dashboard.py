"""
Dashboard HTTP server — serves the real-time dashboard alongside the generated site.
Extends Python's http.server with dashboard routes and SSE.
"""
from __future__ import annotations

import json
import os
import queue
import threading
import time
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from typing import Optional

from events import bus, Event


# ── Path to static assets ────────────────────────────────────────────────────
_THIS_DIR   = Path(__file__).resolve().parent
TEMPLATES   = _THIS_DIR / "templates"
STATIC_DIR  = _THIS_DIR / "static"

  
class DashboardHandler(SimpleHTTPRequestHandler):
    """
    Handles:
      /dashboard           → dashboard HTML page
      /dashboard/events    → SSE stream
      /dashboard/static/*  → dashboard CSS / JS assets
      /*                   → generated site files (default)
    """

    # Set by the factory function
    site_root: Path = Path(".")

    def translate_path(self, path: str) -> str:
        """Route static file requests to the generated site root."""
        # For non-dashboard paths, serve from site_root
        import posixpath
        import urllib.parse
        path = urllib.parse.unquote(path)
        path = posixpath.normpath(path)
        parts = path.split("/")
        result = self.site_root
        for part in parts:
            if not part or part == ".":
                continue
            if part == "..":
                continue
            result = result / part  # type: ignore
        return str(result)

    def do_GET(self) -> None:
        if self.path == "/dashboard" or self.path == "/dashboard/":
            self._serve_dashboard()
        elif self.path == "/dashboard/events":
            self._serve_sse()
        elif self.path.startswith("/dashboard/static/"):
            self._serve_static()
        else:
            super().do_GET()

    def _serve_dashboard(self) -> None:
        """Serve the dashboard HTML page."""
        html_path = TEMPLATES / "dashboard.html"
        if not html_path.exists():
            self.send_error(404, "Dashboard template not found")
            return
        content = html_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def _serve_static(self) -> None:
        """Serve dashboard CSS/JS from the static/ directory."""
        rel = self.path.replace("/dashboard/static/", "", 1)
        file_path = STATIC_DIR / rel
        if not file_path.exists() or not file_path.is_file():
            self.send_error(404)
            return

        ext_map = {
            ".css":  "text/css",
            ".js":   "application/javascript",
            ".png":  "image/png",
            ".svg":  "image/svg+xml",
            ".ico":  "image/x-icon",
        }
        ext = file_path.suffix.lower()
        content_type = ext_map.get(ext, "application/octet-stream")

        content = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def _serve_sse(self) -> None:
        """Stream Server-Sent Events to the dashboard client."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

        sub = bus.subscribe()
        try:
            while True:
                try:
                    evt: Event = sub.get(timeout=30)
                    self.wfile.write(evt.to_sse().encode("utf-8"))
                    self.wfile.flush()
                except queue.Empty:
                    # Send keep-alive comment
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            bus.unsubscribe(sub)

    def log_message(self, format: str, *args) -> None:
        """Suppress default access logs to keep terminal clean."""
        pass


def make_handler(site_root: Path):
    """Create a handler class bound to the given site root."""
    class BoundHandler(DashboardHandler):
        pass
    BoundHandler.site_root = site_root
    return BoundHandler


def start_dashboard_server(site_root: Path, port: int) -> HTTPServer:
    """Start the combined dashboard + site server in a background thread."""
    handler = make_handler(site_root)
    server = HTTPServer(("", port), handler)

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    return server
