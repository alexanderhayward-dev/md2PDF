"""
md2PDF Web - Flask Backend
==========================
API für Markdown zu PDF Konvertierung.

API-Vertrag (produktiv genutzt von TypeGodWeb und SNOption, siehe AGENTS.md):
    POST /export   JSON {"markdown": str, "filename"?: str, "font"?: str, "size"?: int,
                         "lang"?: "de" | "en"  (ohne Angabe: automatisch erkannt)}
                   -> 200 application/pdf als Anhang "<filename>.pdf"
    GET  /health   -> 200 {"status": "ok", ...}
Änderungen daran nur rückwärtskompatibel (neue optionale Felder, neue Routen).
"""

import logging
import os
import time
from io import BytesIO

from flask import Flask, jsonify, render_template, request, send_file, send_from_directory

from converter import SUPPORTED_LANGUAGES, PDFConfig, markdown_to_pdf, render_markdown

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("md2pdf")

MAX_CONTENT_MB = 16
ALLOWED_FONTS = ("Georgia", "Times New Roman", "Palatino", "Helvetica Neue", "Arial")
DEFAULT_FONT = "Georgia"
DEFAULT_SIZE = 11
MIN_SIZE, MAX_SIZE = 6, 24
DEFAULT_FILENAME = "document"
MAX_FILENAME_LENGTH = 150

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_MB * 1024 * 1024


class InvalidRequest(Exception):
    """Fehlerhafte Anfrage, die mit 400 und Klartext beantwortet wird."""


def _read_markdown_request() -> dict:
    """Liest den JSON-Body und gibt ihn mit geprüftem 'markdown' zurück.

    Fehlt 'markdown', gilt es als leerer Text (bisheriges Verhalten: leeres PDF).
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise InvalidRequest('Body muss JSON mit { "markdown": "..." } sein.')
    md_content = data.get("markdown", "")
    if md_content is None:
        md_content = ""
    if not isinstance(md_content, str):
        raise InvalidRequest('"markdown" muss ein Text sein.')
    data["markdown"] = md_content
    return data


def _parse_font(value) -> str:
    # Nur bekannte Namen: Der Wert landet im CSS, freie Eingaben wären CSS-Injection.
    return value if isinstance(value, str) and value in ALLOWED_FONTS else DEFAULT_FONT


def _parse_size(value) -> int:
    if isinstance(value, bool):
        return DEFAULT_SIZE
    try:
        size = int(value)
    except (TypeError, ValueError, OverflowError):
        return DEFAULT_SIZE
    return max(MIN_SIZE, min(MAX_SIZE, size))


def _parse_language(value):
    """'de'/'en' oder None (= automatisch erkennen)."""
    return value if isinstance(value, str) and value in SUPPORTED_LANGUAGES else None


def _parse_filename(value) -> str:
    if not isinstance(value, str):
        return DEFAULT_FILENAME
    name = "".join(c for c in value if c.isalnum() or c in ("-", "_", " ")).strip()
    return name[:MAX_FILENAME_LENGTH].strip() or DEFAULT_FILENAME


@app.errorhandler(InvalidRequest)
def handle_invalid_request(error):
    return jsonify({"error": str(error)}), 400


@app.errorhandler(413)
def handle_too_large(_error):
    return jsonify({"error": f"Dokument zu groß (max. {MAX_CONTENT_MB} MB)."}), 413


@app.route("/")
def index():
    """Hauptseite mit Editor."""
    return render_template("index.html")


@app.route("/preview", methods=["POST"])
def preview():
    """Generiert HTML-Vorschau aus Markdown."""
    data = _read_markdown_request()
    body, language, _title = render_markdown(data["markdown"], _parse_language(data.get("lang")))
    return jsonify({"html": body, "lang": language})


@app.route("/pdf-style.css")
def pdf_style():
    """PDF-Stylesheet für die Web-Vorschau (eine Quelle für Vorschau und PDF)."""
    return send_from_directory(app.root_path, "pdf_style.css", mimetype="text/css")


@app.route("/export", methods=["POST"])
def export_pdf():
    """Generiert PDF aus Markdown."""
    data = _read_markdown_request()
    md_content = data["markdown"]
    font_family = _parse_font(data.get("font"))
    font_size = _parse_size(data.get("size"))
    filename = _parse_filename(data.get("filename"))

    config = PDFConfig(
        language=_parse_language(data.get("lang")), show_date=False, show_branding=False
    )

    extra_css = f"""
        body {{
            font-family: "{font_family}", "Georgia", serif;
            font-size: {font_size}pt;
        }}
        @page {{
            @bottom-right {{
                content: none;
            }}
        }}
        .document-footer {{
            display: none;
        }}
    """

    started = time.monotonic()
    try:
        pdf_bytes = markdown_to_pdf(md_content, config=config, extra_css=extra_css)
    except Exception:
        log.exception("PDF-Erzeugung fehlgeschlagen (%d Zeichen)", len(md_content))
        return jsonify({"error": "PDF-Erzeugung fehlgeschlagen."}), 500

    log.info(
        "export ok: %d Zeichen -> %d Bytes in %.2fs",
        len(md_content), len(pdf_bytes), time.monotonic() - started,
    )
    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{filename}.pdf",
    )


@app.route("/health")
def health():
    """Health check für Railway."""
    return jsonify({"status": "ok", "service": "md2PDF Web"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("DEBUG", "false").lower() == "true")
