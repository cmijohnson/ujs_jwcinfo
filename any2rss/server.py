"""Lightweight HTTP server for serving RSS feeds."""

import logging
import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler
from functools import partial

logger = logging.getLogger(__name__)


class FeedHandler(SimpleHTTPRequestHandler):
    """Serves RSS XML files from the state directory."""

    def __init__(self, state_dir: str, *args, **kwargs):
        self._state_dir = state_dir
        super().__init__(*args, directory=state_dir, **kwargs)

    def log_message(self, format: str, *args) -> None:
        logger.info(f"{self.client_address[0]} - {format % args}")


def start_server(host: str, port: int, state_dir: str) -> HTTPServer:
    """Start HTTP server in a daemon thread. Returns the server instance."""
    handler = partial(FeedHandler, state_dir)
    server = HTTPServer((host, port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logger.info(f"RSS server running at http://{host}:{port}/")
    return server
