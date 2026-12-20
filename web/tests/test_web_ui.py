"""Web-Editor: Vorschau abgeschottet, keine externen Anfragen."""

import re


def test_index_loads_nothing_from_external_hosts(client):
    page = client.get("/").get_data(as_text=True)
    assert "googleapis" not in page and "gstatic" not in page
    assert not re.search(r'(src|href)="https?://', page)


def test_preview_is_a_sandboxed_iframe_without_scripts(client):
    page = client.get("/").get_data(as_text=True)
    iframe = re.search(r'<iframe[^>]*id="preview"[^>]*>', page).group(0)
    assert re.search(r"\bsandbox\b", iframe)
    assert "allow-scripts" not in iframe


def test_font_menu_values_are_accepted_by_the_api(client):
    from app import ALLOWED_FONTS

    page = client.get("/").get_data(as_text=True)
    select = page.split('id="fontSelect"')[1].split("</select>")[0]
    values = re.findall(r'<option value="([^"]+)"', select)
    assert values and all(value in ALLOWED_FONTS for value in values)


def test_pdf_stylesheet_is_served_for_the_preview(client):
    response = client.get("/pdf-style.css")
    assert response.status_code == 200
    assert response.mimetype == "text/css"
    assert b"@page" in response.data


def test_preview_returns_detected_language(client):
    response = client.post("/preview", json={"markdown": "Das ist ein Text, der auf Deutsch ist und nicht anders."})
    assert response.get_json()["lang"] == "de"
