"""
Seitenlayout im PDF: Randfälle aus dem Härtetest vom 2026-12-20.

Vorher: überlange Tabellen/Codeblöcke hinterließen eine fast leere Seite,
lange Codezeilen und breite Bilder wurden am Seitenrand abgeschnitten,
Emojis erschienen als leere Kästchen, "5." begann bei 1.
"""

import base64
import re
import struct
import zlib

from conftest import pdf_reader
from converter import markdown_to_pdf, render_markdown

# A4 in CSS-Pixeln (WeasyPrint-Einheiten im PDF-Inhalt): 793.7 breit, Ränder je 20 mm.
CONTENT_WIDTH_PX = 793.7 - 2 * 75.59


def page_texts(pdf: bytes) -> list:
    return [page.extract_text() or "" for page in pdf_reader(pdf).pages]


def page_of(texts: list, needle: str) -> int:
    return next(i for i, text in enumerate(texts) if needle in text)


def png(width: int, height: int) -> str:
    raw = b"".join(b"\x00" + b"\x46\x82\xb4" * width for _ in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    data = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )
    return base64.b64encode(data).decode()


# --- Überlange Blöcke -----------------------------------------------------------

def long_table(rows: int) -> str:
    body = "\n".join(f"| Zeile-{i:03d} | Eintrag {i} |" for i in range(1, rows + 1))
    return f"| Nr | Bezeichnung |\n|---|---|\n{body}\n"


def test_table_longer_than_a_page_starts_right_after_its_heading():
    pdf = markdown_to_pdf("# Bericht\n\nEinleitung.\n\n## Lange Tabelle\n\n" + long_table(80))
    texts = page_texts(pdf)

    assert page_of(texts, "Lange Tabelle") == page_of(texts, "Zeile-001")
    # Kopfzeile wiederholt sich auf der Folgeseite.
    assert "Bezeichnung" in texts[page_of(texts, "Zeile-080")]


def test_table_that_fits_on_a_page_is_not_split():
    filler = "Ein Absatz mit Text, der die erste Seite füllt. " * 60
    pdf = markdown_to_pdf(f"# Bericht\n\n{filler}\n\n## Tabelle\n\n" + long_table(15))
    texts = page_texts(pdf)

    assert page_of(texts, "Zeile-001") == page_of(texts, "Zeile-015")


def test_code_block_longer_than_a_page_starts_right_after_its_heading():
    code = "\n".join(f"wert_{i:03d} = berechne({i})" for i in range(1, 121))
    pdf = markdown_to_pdf(f"# Code\n\nText.\n\n## Langer Block\n\n```python\n{code}\n```\n")
    texts = page_texts(pdf)

    assert page_of(texts, "Langer Block") == page_of(texts, "wert_001")


def test_only_spanning_blocks_become_breakable():
    body, _, _ = render_markdown("| A |\n|---|\n| 1 |\n\n```\nx\n```\n", breakable=frozenset({2}))
    assert 'id="md2pdf-blk-1"' in body and 'id="md2pdf-blk-2"' in body
    assert body.count("md2pdf-breakable") == 1
    assert '<pre id="md2pdf-blk-2" class="md2pdf-breakable">' in body


# --- Lange Codezeilen -------------------------------------------------------------

def test_long_code_lines_wrap_instead_of_being_cut_off():
    with_spaces = "ANFANG " + "parameter=wert " * 20 + "ENDE"
    without_spaces = "START" + "x" * 200 + "SCHLUSS"
    pdf = markdown_to_pdf(f"```\n{with_spaces}\n{without_spaces}\n```\n")
    lines = page_texts(pdf)[0].splitlines()

    line_of = lambda needle: next(i for i, line in enumerate(lines) if needle in line)
    assert line_of("ANFANG") != line_of("ENDE")
    assert line_of("START") != line_of("SCHLUSS")
    # Kein Trennstrich mitten im Code (Silbentrennung des Fließtexts).
    assert not any(line.rstrip().endswith(("-", "\u2010")) for line in lines)


# --- Bilder -----------------------------------------------------------------------

def test_wide_images_are_scaled_to_the_text_width():
    pdf = markdown_to_pdf(f"![breit](data:image/png;base64,{png(2400, 300)})\n")
    page = pdf_reader(pdf).pages[0]
    content = page.get_contents().get_data().decode("latin1")
    xobjects = page["/Resources"]["/XObject"]
    big = next(name for name in xobjects if xobjects[name].get_object().get("/Width") == 2400)

    drawn_width = float(re.search(rf"([\d.]+) 0 0 -?[\d.]+ [\d.-]+ [\d.-]+ cm\s*{re.escape(big)} Do", content).group(1))
    assert drawn_width <= CONTENT_WIDTH_PX + 1


# --- Emojis -----------------------------------------------------------------------

def test_emojis_use_the_emoji_font():
    pdf = markdown_to_pdf("Status: ✅ erledigt, ❌ offen, 🚀 Start")
    fonts = pdf_reader(pdf).pages[0]["/Resources"]["/Font"]
    names = [str(fonts[key].get_object()["/BaseFont"]) for key in fonts]
    assert any("Noto-Color-Emoji" in name for name in names)


def test_emoji_font_does_not_replace_regular_symbols():
    # ✓ und → sind in den Textschriften vorhanden und sollen dort bleiben.
    pdf = markdown_to_pdf("Text mit ✓ und → ohne Emoji")
    fonts = pdf_reader(pdf).pages[0]["/Resources"]["/Font"]
    names = [str(fonts[key].get_object()["/BaseFont"]) for key in fonts]
    assert not any("Emoji" in name for name in names)


# --- Nummerierte Listen -----------------------------------------------------------

def test_ordered_list_keeps_its_start_number():
    body, _, _ = render_markdown("5. Fünf\n6. Sechs\n")
    assert 'style="counter-reset: list-item 4"' in body
    text = page_texts(markdown_to_pdf("5. Fünf\n6. Sechs\n"))[0]
    assert "5." in text and "6." in text and "1." not in text


def test_ordered_list_starting_at_one_is_unchanged():
    body, _, _ = render_markdown("1. Eins\n2. Zwei\n")
    assert "counter-reset" not in body
