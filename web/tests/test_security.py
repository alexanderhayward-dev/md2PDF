"""
Externe Ressourcen: Kein Zugriff auf lokale Dateien oder interne Adressen.

Hintergrund: Vor dem SafeURLFetcher ließ sich mit
<a rel="attachment" href="file:///etc/passwd"> jede Server-Datei als
PDF-Anhang auslesen, und Bild-/CSS-URLs ließen den Server beliebige
(auch interne) Adressen abrufen.
"""

import pytest

import url_fetcher
from conftest import pdf_reader
from url_fetcher import BlockedURLError, SafeURLFetcher, is_public_ip


@pytest.fixture
def recorded_fetches(monkeypatch):
    """Zeichnet jede URL auf, die WeasyPrint laden möchte."""
    urls = []
    original = SafeURLFetcher.fetch

    def recording_fetch(self, url, headers=None):
        urls.append(url)
        return original(self, url, headers)

    monkeypatch.setattr(SafeURLFetcher, "fetch", recording_fetch)
    return urls


def _all_pdf_bytes(data: bytes) -> bytes:
    """Alle (dekomprimierten) Stream-Inhalte eines PDFs, um nach Leaks zu suchen."""
    reader = pdf_reader(data)
    chunks = [data]
    for obj_num in range(1, int(reader.trailer["/Size"])):
        try:
            obj = reader.get_object(obj_num)
        except Exception:
            continue
        if hasattr(obj, "get_data"):
            try:
                chunks.append(obj.get_data())
            except Exception:
                pass
    return b"".join(chunks)


# --- Ende-zu-Ende über die API ------------------------------------------------

@pytest.mark.parametrize(
    "markup",
    [
        '<a rel="attachment" href="file:///etc/passwd">x</a>',
        '<link rel="attachment" href="file:///etc/passwd">',
        '<a rel="attachment" href="file:///proc/self/environ">x</a>',
        '<img src="file:///etc/passwd">',
        '<style>@import url("file:///etc/passwd");</style>',
    ],
)
def test_local_files_are_never_embedded(client, markup):
    response = client.post("/export", json={"markdown": f"# Test\n\n{markup}\n"})

    assert response.status_code == 200
    assert not pdf_reader(response.data).attachments
    content = _all_pdf_bytes(response.data)
    assert b"root:x:0:0" not in content
    assert b"PATH=" not in content


def test_font_parameter_cannot_inject_css(client, recorded_fetches):
    font = 'x"; } body { background: url(http://10.1.2.3/css) } p { x: "'
    response = client.post("/export", json={"markdown": "hi", "font": font})

    assert response.status_code == 200
    assert recorded_fetches == []


def test_size_parameter_cannot_inject_css(client, recorded_fetches):
    size = "1; } body { background: url(http://10.1.2.3/css) } x {"
    response = client.post("/export", json={"markdown": "hi", "size": size})

    assert response.status_code == 200
    assert recorded_fetches == []


def test_private_image_url_does_not_break_rendering(client):
    response = client.post("/export", json={"markdown": "![x](http://169.254.169.254/latest)\n\nText"})
    assert response.status_code == 200
    assert response.data.startswith(b"%PDF")


# --- SafeURLFetcher direkt ----------------------------------------------------

@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "FILE:///etc/passwd",
        "ftp://example.com/x",
        "gopher://example.com/",
        "jar:file:///x!/y",
    ],
)
def test_fetcher_rejects_disallowed_protocols(url):
    with pytest.raises(ValueError):
        SafeURLFetcher().fetch(url)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:9/x",
        "http://localhost:9/x",
        "http://10.0.0.1/x",
        "http://192.168.1.1/x",
        "http://169.254.169.254/latest/meta-data",
        "http://100.64.0.1/x",
        "http://[::1]:9/x",
        "http://[::ffff:127.0.0.1]:9/x",
        "https://127.0.0.1:9/x",
    ],
)
def test_fetcher_blocks_non_public_addresses(url):
    with pytest.raises(BlockedURLError):
        SafeURLFetcher().fetch(url)


def test_fetcher_allows_data_uris():
    response = SafeURLFetcher().fetch("data:text/plain;base64,aGFsbG8=")
    assert response.read() == b"hallo"


@pytest.mark.parametrize(
    "address, public",
    [
        ("8.8.8.8", True),
        ("2606:4700:4700::1111", True),
        ("127.0.0.1", False),
        ("10.1.2.3", False),
        ("172.16.0.1", False),
        ("192.168.0.1", False),
        ("169.254.169.254", False),
        ("100.64.0.1", False),
        ("0.0.0.0", False),
        ("::1", False),
        ("fd12::1", False),
        ("fe80::1%eth0", False),
        ("::ffff:10.0.0.1", False),
    ],
)
def test_is_public_ip(address, public):
    assert is_public_ip(address) is public


# --- Verhalten bei erlaubten Zielen (lokaler Server, als 'öffentlich' markiert) --

@pytest.fixture
def treat_127_0_0_1_as_public(monkeypatch):
    monkeypatch.setattr(url_fetcher, "is_public_ip", lambda address: address == "127.0.0.1")


def test_fetcher_loads_allowed_http_resources(local_server, treat_127_0_0_1_as_public):
    port = local_server.server_address[1]
    response = SafeURLFetcher().fetch(f"http://127.0.0.1:{port}/ok")
    assert response.read() == b"hallo"


def test_redirect_to_private_address_is_blocked(local_server, treat_127_0_0_1_as_public):
    port = local_server.server_address[1]
    with pytest.raises(BlockedURLError):
        SafeURLFetcher().fetch(f"http://127.0.0.1:{port}/redirect-private")
    assert local_server.hits == ["/redirect-private"]


def test_redirect_to_file_is_blocked(local_server, treat_127_0_0_1_as_public):
    port = local_server.server_address[1]
    with pytest.raises(Exception):
        SafeURLFetcher().fetch(f"http://127.0.0.1:{port}/redirect-file")


def test_oversized_resources_are_rejected(local_server, treat_127_0_0_1_as_public, monkeypatch):
    monkeypatch.setattr(url_fetcher, "MAX_RESOURCE_BYTES", 1000)
    local_server.RequestHandlerClass.big_size = 1001
    port = local_server.server_address[1]
    with pytest.raises(BlockedURLError):
        SafeURLFetcher().fetch(f"http://127.0.0.1:{port}/big")


def test_number_of_remote_fetches_is_limited(local_server, treat_127_0_0_1_as_public, monkeypatch):
    monkeypatch.setattr(url_fetcher, "MAX_REMOTE_FETCHES", 2)
    port = local_server.server_address[1]
    fetcher = SafeURLFetcher()
    fetcher.fetch(f"http://127.0.0.1:{port}/ok")
    fetcher.fetch(f"http://127.0.0.1:{port}/ok")
    with pytest.raises(BlockedURLError):
        fetcher.fetch(f"http://127.0.0.1:{port}/ok")
