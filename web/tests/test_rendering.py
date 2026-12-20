"""
Markdown-Darstellung (CommonMark + GitHub-Erweiterungen).

Die Fälle stammen aus echten Dokumenten der Konsumenten: KI-generiertes
Markdown mit Listen direkt nach Absätzen, 2er-Einrückung und Aufgabenlisten
(TypeGod) sowie Bewertungslisten nach einem Absatz (SNOption-Steckbriefe).
"""

import pytest

from conftest import pdf_text
from converter import detect_language, render_markdown


def html(md: str, language: str = "de") -> str:
    return render_markdown(md, language)[0]


# --- Listen -------------------------------------------------------------------

def test_list_directly_after_paragraph():
    out = html("Einleitung:\n- Punkt A\n- Punkt B\n")
    assert "<ul>" in out
    assert "<li>Punkt A</li>" in out


def test_nested_list_with_two_space_indent():
    out = html("- Oben\n  - Unten\n  - Auch unten\n- Wieder oben\n")
    assert out.count("<ul>") == 2
    assert "Unten" in out.split("<ul>")[2]


def test_snoption_rating_list_after_paragraph():
    md = "Die Bewertung im Überblick:\n* **Daten:** Hoch, deutsches Hosting.\n* **Betrieb:** Mittel.\n"
    out = html(md)
    assert "<ul>" in out
    assert "<strong>Daten:</strong>" in out


def test_ordered_and_task_lists_stay_separate():
    out = html("1. Erstens\n2. Zweitens\n\n- [ ] offen\n- [x] erledigt\n")
    assert "<ol>" in out
    assert 'class="contains-task-list"' in out
    assert "[ ]" not in out and "[x]" not in out


def test_task_checkboxes_are_styled_spans_not_inputs():
    out = html("- [ ] offen\n- [x] erledigt\n")
    assert "<input" not in out
    assert '<span class="task-checkbox open"></span> offen' in out
    assert '<span class="task-checkbox checked"></span> erledigt' in out


# --- Inline-Formatierung -------------------------------------------------------

def test_strikethrough():
    assert "<s>weg</s>" in html("Das ist ~~weg~~.")


def test_german_quotes_for_german_text():
    assert "„Alles-Könner“" in html('Zammad ist kein "Alles-Könner".', "de")


def test_english_quotes_for_english_text():
    assert "“quoted”" in html('This is "quoted".', "en")


def test_apostrophe():
    assert "geht’s" in html("Wie geht's?", "de")


def test_dashes_and_ellipsis():
    out = html("A -- B --- C ...")
    assert "A – B — C …" in out


def test_no_copyright_replacement():
    # Aufzählungen wie (a), (b), (c) dürfen nicht zu © werden.
    assert "(c)" in html("Varianten (a), (b), (c)")


def test_code_is_not_touched_by_typography():
    out = html('Befehl `git push --force "x"` und\n\n```\na -- b "c"\n```\n')
    assert "--force &quot;x&quot;" in out
    assert "a -- b &quot;c&quot;" in out


def test_bare_urls_become_links_without_trailing_dot():
    out = html("Siehe https://example.org/pfad.")
    assert '<a href="https://example.org/pfad">https://example.org/pfad</a>.' in out


def test_urls_keep_double_dashes():
    out = html("Siehe https://example.org/a--b")
    assert "https://example.org/a--b</a>" in out


def test_footnotes():
    out = html("Text[^1].\n\n[^1]: Die Fußnote.\n")
    assert 'class="footnote-ref"' in out
    assert 'class="footnotes"' in out
    assert "Die Fußnote." in out


def test_table_with_alignment():
    out = html("| A | B |\n|:--|--:|\n| 1 | 2 |\n")
    assert "<table>" in out
    assert 'style="text-align:right"' in out


def test_raw_html_is_kept():
    assert '<div class="page-break"></div>' in html('Text\n\n<div class="page-break"></div>\n\nWeiter')


def test_heading_ids_github_style():
    out = html("## 1. Management Summary & Elevator Pitch\n\n## Übersicht\n")
    assert 'id="1-management-summary--elevator-pitch"' in out
    assert 'id="übersicht"' in out


def test_title_from_first_h1():
    _, _, title = render_markdown("```\n# kein Titel\n```\n\n# Echter **Titel**\n")
    assert title == "Echter Titel"


# --- Sonderformatierungen -------------------------------------------------------

def test_executive_summary_box_until_hr():
    out = html("# T\n\n## Executive Summary\n\nKurz.\n\n- Punkt\n\n---\n\nDanach.\n")
    box = out.split('<div class="executive-summary">')[1].split("</div>")[0]
    assert "Kurz." in box and "<li>Punkt</li>" in box
    assert "Danach." not in box


def test_executive_summary_box_until_next_h2_or_end():
    out = html("## executive summary\n\nKurz.\n\n### Detail\n\nMehr.\n\n## Weiter\n\nRest.")
    box = out.split('<div class="executive-summary">')[1].split("</div>")[0]
    assert "Mehr." in box and "Rest." not in box
    assert '<div class="executive-summary">' in html("## Executive Summary\n\nNur das.")


def test_executive_summary_inside_code_block_is_ignored():
    out = html("```\n## Executive Summary\n\nText\n```\n")
    assert "executive-summary" not in out


def test_bibliography_entries_become_separate_paragraphs():
    md = (
        "## Literaturverzeichnis\n\n"
        "[1] Müller (2025). Märkte. https://example.org/a.\n"
        "[2] Schmidt (2026). Daten.\n"
    )
    out = html(md)
    assert 'class="bibliography-heading"' in out
    assert out.count('<p class="bibliography-entry">') == 2
    assert '<a href="https://example.org/a">' in out


def test_bibliography_inside_code_block_is_ignored():
    out = html("```\n## References\n[1] x\n```\n")
    assert "bibliography" not in out


# --- Spracherkennung -------------------------------------------------------------

@pytest.mark.parametrize(
    "text, expected",
    [
        ("Das ist ein deutscher Text, der mit der Sprache nicht viel zu tun hat.", "de"),
        ("This is an English text that is not about the language at all, and it has many words.", "en"),
        ("", "de"),
        ("# Titel\n\n```python\nfor x in the list: print(x)  # the and is are of to\n```\n", "de"),
        ("Kurz.", "de"),
    ],
)
def test_detect_language(text, expected):
    assert detect_language(text) == expected


def test_language_sets_html_lang_and_quotes(client):
    english = 'This is a "test" of the English document, and it is written for the reader.'
    response = client.post("/preview", json={"markdown": english})
    assert "“test”" in response.get_json()["html"]
    response = client.post("/preview", json={"markdown": english, "lang": "de"})
    assert "„test“" in response.get_json()["html"]


# --- Ende-zu-Ende im PDF ---------------------------------------------------------

def test_pdf_contains_rendered_constructs(client):
    md = "# Plan\n\nSchritte:\n- [x] Erledigt\n- [ ] Offen\n  - Unterpunkt\n\nDas ist ~~alt~~ \"neu\".\n"
    response = client.post("/export", json={"markdown": md})
    text = pdf_text(response.data)
    assert response.status_code == 200
    assert "[x]" not in text and "[ ]" not in text
    assert "Unterpunkt" in text
    assert "„neu“" in text
