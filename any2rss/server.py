"""Lightweight HTTP server for serving RSS feeds and frontend."""

import logging
import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent.parent / "static"
STATE_DIR = Path(__file__).parent.parent / "state"


class MultiDirHandler(SimpleHTTPRequestHandler):
    """Serves: / → static/index.html, /*.xml → state/*.xml, /state/* → state/*"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATE_DIR), **kwargs)

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self.send_file(STATIC_DIR / "index.html", "text/html")
        elif self.path.startswith("/state/"):
            fname = self.path[7:]  # strip /state/
            self.send_file(STATE_DIR / fname, "application/xml")
        else:
            super().do_GET()

    def send_file(self, path: Path, content_type: str):
        if not path.exists():
            self.send_error(404)
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args) -> None:
        logger.info(f"{self.client_address[0]} - {format % args}")


def start_server(host: str, port: int, state_dir: str | None = None) -> HTTPServer:
    """Start HTTP server in a daemon thread."""
    if state_dir:
        global STATE_DIR
        STATE_DIR = Path(state_dir)
    server = HTTPServer((host, port), MultiDirHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logger.info(f"RSS server running at http://{host}:{port}/")
    return server
