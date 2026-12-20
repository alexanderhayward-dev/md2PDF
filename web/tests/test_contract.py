"""
API-Vertrag, auf den sich produktive Konsumenten verlassen.

Schlägt hier etwas fehl, bricht wahrscheinlich TypeGodWeb oder SNOption.
Siehe AGENTS.md, Abschnitt "API Consumers".
"""

from conftest import pdf_text

SAMPLE = "# Quartalsbericht\n\nUmsatz ist **gestiegen**.\n\n| A | B |\n|---|---|\n| 1 | 2 |\n"


def test_typegod_payload_returns_pdf(client):
    # TypeGodWeb: src/app/api/convert/md-to-pdf/route.ts sendet nur { markdown }.
    response = client.post("/export", json={"markdown": SAMPLE})

    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF")
    assert "attachment" in response.headers["Content-Disposition"]
    assert "document.pdf" in response.headers["Content-Disposition"]
    text = pdf_text(response.data)
    assert "Quartalsbericht" in text
    assert "gestiegen" in text


def test_snoption_payload_uses_filename(client):
    # SNOption-Dashboard: api/md-to-pdf.js sendet { markdown, filename } und
    # reicht Content-Disposition an den Browser durch.
    response = client.post("/export", json={"markdown": SAMPLE, "filename": "Steckbrief"})

    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert "Steckbrief.pdf" in response.headers["Content-Disposition"]


def test_web_ui_payload_with_font_and_size(client):
    response = client.post(
        "/export",
        json={"markdown": SAMPLE, "font": "Arial", "size": 13, "filename": "mein doc"},
    )

    assert response.status_code == 200
    assert response.data.startswith(b"%PDF")
    assert "mein doc.pdf" in response.headers["Content-Disposition"]


def test_empty_markdown_still_returns_pdf(client):
    # Bisheriges Verhalten: leerer Text ergibt ein leeres PDF, keinen Fehler.
    response = client.post("/export", json={"markdown": ""})
    assert response.status_code == 200
    assert response.data.startswith(b"%PDF")


def test_missing_markdown_is_treated_as_empty(client):
    response = client.post("/export", json={})
    assert response.status_code == 200
    assert response.data.startswith(b"%PDF")


def test_umlauts_survive(client):
    response = client.post("/export", json={"markdown": "Größe, Übermaß, Äpfel – ß"})
    assert "Größe, Übermaß, Äpfel" in pdf_text(response.data)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_preview_returns_html(client):
    response = client.post("/preview", json={"markdown": "# Hallo"})
    assert response.status_code == 200
    assert "<h1" in response.get_json()["html"]


def test_index_page_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"md2PDF" in response.data
