"""
Sicherer URL-Fetcher für WeasyPrint
===================================

WeasyPrint lädt alles nach, worauf ein Dokument verweist: Bilder, Stylesheets,
Schriften und Anhänge (<a rel="attachment">). Mit dem Standard-Fetcher gehören
dazu auch file://-URLs und interne Adressen. Da der Dienst öffentlich ist und
beliebiges Markdown (inkl. Roh-HTML) annimmt, könnte so jeder Server-Dateien
als PDF-Anhang auslesen oder den Server interne Adressen abfragen lassen.

Dieser Fetcher erlaubt deshalb nur:
- data:-URIs (eingebettete Bilder),
- http(s) zu öffentlichen IP-Adressen.

Die IP-Prüfung passiert beim Verbindungsaufbau selbst und für jede Weiterleitung
neu. Prüfung und Verbindung nutzen dieselbe DNS-Auflösung, ein Umbiegen des
Hostnamens zwischen Prüfung und Verbindung (DNS-Rebinding) greift daher nicht.
"""

import http.client
import ipaddress
import socket
from urllib import request

from weasyprint.urls import URLFetcher, URLFetcherResponse

ALLOWED_SCHEMES = ("data", "http", "https")
TIMEOUT_SECONDS = 10
MAX_RESOURCE_BYTES = 10 * 1024 * 1024
MAX_REMOTE_FETCHES = 50


class BlockedURLError(ValueError):
    """Ressource wurde aus Sicherheitsgründen nicht geladen."""


def is_public_ip(address: str) -> bool:
    """True, wenn die Adresse im öffentlichen Internet liegt."""
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global


def _safe_create_connection(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT,
                            source_address=None, *args, **kwargs):
    """Ersatz für socket.create_connection, der nur öffentliche Ziele zulässt."""
    host, port = address[0], address[1]
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if any(not is_public_ip(info[4][0]) for info in infos):
        raise BlockedURLError(f"Zieladresse ist nicht öffentlich: {host}")

    last_error = None
    for family, socktype, proto, _, sockaddr in infos:
        sock = socket.socket(family, socktype, proto)
        try:
            if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(sockaddr)
            return sock
        except OSError as error:
            last_error = error
            sock.close()
    raise last_error or OSError(f"Keine Adresse für {host}")


class _SafeHTTPConnection(http.client.HTTPConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = _safe_create_connection


class _SafeHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = _safe_create_connection


# handler_order < 500: Diese Handler laufen vor den Standard-Handlern, die
# WeasyPrint registriert, und geben immer eine Antwort oder einen Fehler zurück.
class _SafeHTTPHandler(request.HTTPHandler):
    handler_order = 100

    def http_open(self, req):
        return self.do_open(_SafeHTTPConnection, req)


class _SafeHTTPSHandler(request.HTTPSHandler):
    handler_order = 100

    def https_open(self, req):
        return self.do_open(_SafeHTTPSConnection, req, context=self._context)


class SafeURLFetcher(URLFetcher):
    """URL-Fetcher mit Protokoll-, Adress-, Größen- und Mengenlimit.

    Pro Dokument eine neue Instanz verwenden: Der Zähler für entfernte Abrufe
    gilt pro Instanz.
    """

    def __init__(self, timeout=TIMEOUT_SECONDS, ssl_context=None, **kwargs):
        super().__init__(
            timeout=timeout,
            ssl_context=ssl_context,
            allowed_protocols=ALLOWED_SCHEMES,
            **kwargs,
        )
        self.add_handler(_SafeHTTPHandler())
        self.add_handler(_SafeHTTPSHandler(context=ssl_context))
        self._remote_fetches = 0

    def fetch(self, url, headers=None):
        scheme = url.split(":", 1)[0].strip().lower()
        if scheme not in ALLOWED_SCHEMES:
            raise BlockedURLError(f"Protokoll nicht erlaubt: {scheme}")
        if scheme in ("http", "https"):
            self._remote_fetches += 1
            if self._remote_fetches > MAX_REMOTE_FETCHES:
                raise BlockedURLError("Zu viele externe Ressourcen im Dokument")

        response = super().fetch(url, headers)
        try:
            body = response.read(MAX_RESOURCE_BYTES + 1)
        finally:
            response.close()
        if len(body) > MAX_RESOURCE_BYTES:
            raise BlockedURLError(f"Ressource zu groß: {url[:100]}")
        return URLFetcherResponse(response.url, body, response.headers, response.status)
