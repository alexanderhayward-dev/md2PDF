"""Eingabeprüfung: fehlerhafte Anfragen ergeben 400 mit JSON statt Absturz."""

import pytest

import app as app_module
from app import _parse_filename, _parse_font, _parse_size


@pytest.mark.parametrize("route", ["/export", "/preview"])
def test_non_json_body_is_400(client, route):
    response = client.post(route, data="kein json", content_type="text/plain")
    assert response.status_code == 400
    assert "error" in response.get_json()


@pytest.mark.parametrize("route", ["/export", "/preview"])
@pytest.mark.parametrize("body", [[1, 2], "text", 42])
def test_json_that_is_not_an_object_is_400(client, route, body):
    response = client.post(route, json=body)
    assert response.status_code == 400


@pytest.mark.parametrize("route", ["/export", "/preview"])
def test_markdown_must_be_string(client, route):
    response = client.post(route, json={"markdown": 123})
    assert response.status_code == 400
    assert "markdown" in response.get_json()["error"]


def test_too_large_body_is_413_json(client):
    response = client.post("/export", json={"markdown": "x" * (17 * 1024 * 1024)})
    assert response.status_code == 413
    assert "error" in response.get_json()


def test_internal_errors_do_not_leak_details(client, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("geheimes internes Detail /app/irgendwas")

    monkeypatch.setattr(app_module, "markdown_to_pdf", boom)
    response = client.post("/export", json={"markdown": "# x"})

    assert response.status_code == 500
    assert "geheimes" not in response.get_data(as_text=True)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("Arial", "Arial"),
        ("Times New Roman", "Times New Roman"),
        (None, "Georgia"),
        ("Comic Sans", "Georgia"),
        ('x"; } body { background: url(http://10.0.0.1/) } p { x: "', "Georgia"),
        (["Arial"], "Georgia"),
    ],
)
def test_parse_font_only_allows_known_fonts(value, expected):
    assert _parse_font(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        (11, 11), ("13", 13), (12.7, 12), (1, 6), (500, 24),
        (None, 11), ("abc", 11), ("1; } h1 {", 11), (True, 11), (float("inf"), 11),
    ],
)
def test_parse_size_is_int_and_clamped(value, expected):
    assert _parse_size(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("Steckbrief", "Steckbrief"),
        ("../../etc/passwd", "etcpasswd"),
        ("Bericht 2026_v2-final", "Bericht 2026_v2-final"),
        ("Größe", "Größe"),
        ("", "document"),
        ("///", "document"),
        (None, "document"),
        (123, "document"),
    ],
)
def test_parse_filename_is_sanitized(value, expected):
    assert _parse_filename(value) == expected


def test_parse_filename_is_length_limited():
    assert len(_parse_filename("a" * 1000)) == 150
