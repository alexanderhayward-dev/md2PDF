import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import app as flask_app  # noqa: E402


@pytest.fixture
def client():
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as client:
        yield client


def pdf_reader(data: bytes) -> PdfReader:
    return PdfReader(BytesIO(data))


def pdf_text(data: bytes) -> str:
    return "\n".join(page.extract_text() or "" for page in pdf_reader(data).pages)


class _Handler(BaseHTTPRequestHandler):
    big_size = 0

    def do_GET(self):
        port = self.server.server_address[1]
        routes = {
            "/ok": (200, {}, b"hallo"),
            "/big": (200, {}, b"x" * self.big_size),
            "/redirect-private": (302, {"Location": f"http://127.0.0.2:{port}/ok"}, b""),
            "/redirect-file": (302, {"Location": "file:///etc/passwd"}, b""),
        }
        status, headers, body = routes.get(self.path, (404, {}, b""))
        self.server.hits.append(self.path)
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def local_server():
    """HTTP-Server auf 127.0.0.1; Tests erklären ihn bei Bedarf per Monkeypatch für 'öffentlich'."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.hits = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()
