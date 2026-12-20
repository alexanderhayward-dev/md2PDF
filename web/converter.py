"""
md2PDF Web Converter
====================
Markdown -> HTML -> PDF.

Markdown wird nach CommonMark + GitHub-Erweiterungen gelesen (markdown-it-py):
Tabellen, Aufgabenlisten, Durchstreichen, Fußnoten, automatische Links.
Raw-HTML bleibt erlaubt; was davon nachgeladen wird, kontrolliert der
SafeURLFetcher (url_fetcher.py).

Dieselbe Funktion render_markdown() liefert das HTML für die Web-Vorschau und
für das PDF.
"""

import html
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Dict, FrozenSet, List, Optional, Tuple

from markdown_it import MarkdownIt
from markdown_it.rules_core import StateCore
from markdown_it.token import Token
from mdit_py_plugins.anchors import anchors_plugin
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.tasklists import tasklists_plugin

SUPPORTED_LANGUAGES = ("de", "en")
DEFAULT_LANGUAGE = "de"

# Typografische Anführungszeichen: doppelt öffnend/schließend, einfach öffnend/schließend.
QUOTES = {"de": "„“‚‘", "en": "“”‘’"}

# Überschriften (h2, Groß-/Kleinschreibung egal), die eine Sonderformatierung auslösen.
EXECUTIVE_SUMMARY_TITLES = {"executive summary"}
BIBLIOGRAPHY_TITLES = {"literaturverzeichnis", "references", "bibliography"}

_REFERENCE_START = re.compile(r"^\[\d+\]")
# Marker für Tabellen/Codeblöcke: id="md2pdf-blk-<n>" am Block, "<n>-end" dahinter.
_BLOCK_ANCHOR = re.compile(r"md2pdf-blk-(\d+)(-end)?")
BREAKABLE_CLASS = "md2pdf-breakable"
_CODE_SPANS = re.compile(r"```.*?```|~~~.*?~~~|`[^`\n]*`", re.DOTALL)
_WORDS = re.compile(r"[a-zäöüß]+")
# Häufige Wörter, die (fast) nur in einer der beiden Sprachen vorkommen.
_DE_WORDS = frozenset(
    "der die das und ist nicht mit für auf ein eine einen zu von dem den des sich "
    "auch im werden wird wir sie es oder bei nach wie aus sind über noch nur kann".split()
)
_EN_WORDS = frozenset(
    "the and is are of to for with that this be on not it as by or from we you "
    "at which can has have will was were their there".split()
)


class PDFConfig:
    """Konfiguration für die PDF-Generierung.

    language=None: Sprache wird aus dem Text erkannt (siehe detect_language).
    """

    def __init__(
        self,
        language: Optional[str] = None,
        show_date: bool = False,
        show_branding: bool = False,
    ):
        self.language = language
        self.show_date = show_date
        self.show_branding = show_branding

    def get_months(self, language: str) -> Dict[int, str]:
        german = {
            1: "Januar", 2: "Februar", 3: "März", 4: "April",
            5: "Mai", 6: "Juni", 7: "Juli", 8: "August",
            9: "September", 10: "Oktober", 11: "November", 12: "Dezember"
        }
        english = {
            1: "January", 2: "February", 3: "March", 4: "April",
            5: "May", 6: "June", 7: "July", 8: "August",
            9: "September", 10: "October", 11: "November", 12: "December"
        }
        return german if language == "de" else english

    def format_date(self, language: str, dt: Optional[datetime] = None) -> str:
        dt = dt or datetime.now()
        months = self.get_months(language)
        if language == "de":
            return f"{dt.day}. {months[dt.month]} {dt.year}"
        return f"{months[dt.month]} {dt.day}, {dt.year}"


def detect_language(md_content: str) -> str:
    """'en' bei klar englischem Text, sonst 'de' (Hauptsprache der Nutzer)."""
    words = _WORDS.findall(_CODE_SPANS.sub(" ", md_content).lower())
    de = sum(word in _DE_WORDS for word in words)
    en = sum(word in _EN_WORDS for word in words)
    return "en" if en >= 5 and en > de * 1.5 else "de"


# --- Eigene Regeln für den Token-Strom ----------------------------------------

def _html_block(content: str) -> Token:
    token = Token("html_block", "", 0)
    token.content = content
    return token


def _heading_title(tokens: List[Token], index: int) -> str:
    return tokens[index + 1].content.strip().lower()


def _is_h2(tokens: List[Token], index: int, titles: set) -> bool:
    token = tokens[index]
    return (
        token.type == "heading_open" and token.tag == "h2" and token.level == 0
        and _heading_title(tokens, index) in titles
    )


def _ends_section(token: Token) -> bool:
    return token.level == 0 and (
        token.type == "hr" or (token.type == "heading_open" and token.tag in ("h1", "h2"))
    )


def _executive_summary_rule(state: StateCore) -> None:
    """Umschließt den Abschnitt unter '## Executive Summary' mit einer Box.

    Der Abschnitt endet an der nächsten Trennlinie (---) oder h1/h2.
    """
    tokens, out, i = state.tokens, [], 0
    while i < len(tokens):
        if _is_h2(tokens, i, EXECUTIVE_SUMMARY_TITLES):
            out.extend(tokens[i:i + 3])  # heading_open, inline, heading_close
            i += 3
            out.append(_html_block('<div class="executive-summary">\n'))
            while i < len(tokens) and not _ends_section(tokens[i]):
                out.append(tokens[i])
                i += 1
            out.append(_html_block("</div>\n"))
            continue
        out.append(tokens[i])
        i += 1
    state.tokens = out


def _split_reference_lines(inline: Token) -> List[List[Token]]:
    """Teilt einen Absatz an Zeilenumbrüchen, nach denen '[n]' beginnt."""
    groups: List[List[Token]] = [[]]
    children = inline.children or []
    for index, child in enumerate(children):
        following = children[index + 1] if index + 1 < len(children) else None
        if (
            child.type == "softbreak" and following is not None
            and following.type == "text" and _REFERENCE_START.match(following.content)
        ):
            groups.append([])
            continue
        groups[-1].append(child)
    return [group for group in groups if group]


def _bibliography_rule(state: StateCore) -> None:
    """Ab '## Literaturverzeichnis' / References / Bibliography bis Dokumentende:
    jeder Eintrag '[n] …' wird ein eigener Absatz mit hängendem Einzug (CSS).
    """
    tokens, out, i, active = state.tokens, [], 0, False
    while i < len(tokens):
        token = tokens[i]
        if _is_h2(tokens, i, BIBLIOGRAPHY_TITLES):
            active = True
            token.attrJoin("class", "bibliography-heading")
        if active and token.type == "paragraph_open" and token.level == 0:
            inline, close = tokens[i + 1], tokens[i + 2]
            for group in _split_reference_lines(inline):
                p_open = Token("paragraph_open", "p", 1)
                p_open.attrJoin("class", "bibliography-entry")
                p_open.map, p_open.block = token.map, True
                new_inline = Token("inline", "", 0)
                new_inline.children = group
                new_inline.content = "".join(child.content for child in group)
                p_close = Token("paragraph_close", "p", -1)
                p_close.block = True
                out.extend([p_open, new_inline, p_close])
            i += 3
            continue
        out.append(token)
        i += 1
    state.tokens = out


_TYPOGRAPHY = (("---", "\u2014"), ("--", "\u2013"), ("...", "\u2026"))


def _typography_rule(state: StateCore) -> None:
    """--- -> Geviertstrich, -- -> Halbgeviertstrich, ... -> Auslassung.

    Wie zuvor die smarty-Erweiterung, aber ohne (c)/(tm)-Ersetzungen.
    Code und automatisch verlinkte URLs bleiben unverändert.
    """
    for block in state.tokens:
        if block.type != "inline" or not block.children:
            continue
        link_depth = 0
        for child in block.children:
            if child.type == "link_open" and child.markup in ("linkify", "autolink"):
                link_depth += 1
            elif child.type == "link_close" and link_depth:
                link_depth -= 1
            elif child.type == "text" and not link_depth:
                for old, new in _TYPOGRAPHY:
                    child.content = child.content.replace(old, new)


_CHECKBOX = re.compile(r'<input class="task-list-item-checkbox"(?P<checked> checked="checked")?[^>]*>')


def _task_checkbox_rule(state: StateCore) -> None:
    """Ersetzt die <input>-Checkboxen durch gestaltbare Elemente (PDF hat keine Formulare)."""
    for block in state.tokens:
        for child in (block.children or []) if block.type == "inline" else []:
            if child.type == "html_inline" and (match := _CHECKBOX.match(child.content)):
                state_class = "checked" if match.group("checked") else "open"
                child.content = f'<span class="task-checkbox {state_class}"></span>'


def _ordered_list_start_rule(state: StateCore) -> None:
    """<ol start="5"> ignoriert WeasyPrint; der Zähler wird deshalb per CSS gesetzt."""
    for token in state.tokens:
        if token.type == "ordered_list_open":
            start = token.attrGet("start")
            if start is not None and str(start).isdigit() and int(start) != 1:
                token.attrSet("style", f"counter-reset: list-item {int(start) - 1}")


def _block_marker_rule(state: StateCore) -> None:
    """Nummeriert Tabellen und Codeblöcke und setzt einen Endmarker dahinter.

    Tabellen und Codeblöcke werden per CSS zusammengehalten (kein Seitenumbruch
    mitten im Block). Ist ein Block länger als eine Seite, schiebt WeasyPrint
    ihn trotzdem auf die nächste Seite und lässt eine fast leere Seite zurück.
    markdown_to_pdf() erkennt solche Blöcke an den Markern (Start- und Endseite
    verschieden) und setzt sie mit der Klasse md2pdf-breakable neu.
    """
    breakable = state.env.get("md2pdf_breakable", frozenset())
    out: List[Token] = []
    open_tables: List[int] = []
    number = 0
    for token in state.tokens:
        out.append(token)
        if token.type in ("table_open", "fence", "code_block"):
            number += 1
            token.meta["md2pdf_block"] = number
            if token.type == "table_open":
                open_tables.append(number)
                token.attrSet("id", f"md2pdf-blk-{number}")
                if number in breakable:
                    token.attrJoin("class", BREAKABLE_CLASS)
            else:
                out.append(_html_block(f'<span id="md2pdf-blk-{number}-end"></span>\n'))
        elif token.type == "table_close" and open_tables:
            out.append(_html_block(f'<span id="md2pdf-blk-{open_tables.pop()}-end"></span>\n'))
    state.tokens = out


def _decorate_pre(render_rule):
    """Renderer-Hülle für fence/code_block: id und ggf. Klasse an das <pre>."""
    def rule(self, tokens, idx, options, env):
        html_out = render_rule(tokens, idx, options, env)
        number = tokens[idx].meta.get("md2pdf_block")
        if number is None:
            return html_out
        attrs = f' id="md2pdf-blk-{number}"'
        if number in env.get("md2pdf_breakable", frozenset()):
            attrs += f' class="{BREAKABLE_CLASS}"'
        return html_out.replace("<pre", f"<pre{attrs}", 1)
    return rule


@lru_cache(maxsize=None)
def _parser(language: str) -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": True, "linkify": True, "typographer": True})
    md.options["quotes"] = QUOTES[language]
    md.enable(["table", "strikethrough", "linkify", "smartquotes"])
    md.use(tasklists_plugin)
    md.use(footnote_plugin)
    md.use(anchors_plugin, max_level=6)
    md.core.ruler.after("block", "executive_summary", _executive_summary_rule)
    md.core.ruler.push("bibliography", _bibliography_rule)
    md.core.ruler.push("typography", _typography_rule)
    md.core.ruler.push("task_checkbox", _task_checkbox_rule)
    md.core.ruler.push("ordered_list_start", _ordered_list_start_rule)
    md.core.ruler.push("block_markers", _block_marker_rule)
    for name in ("fence", "code_block"):
        md.add_render_rule(name, _decorate_pre(md.renderer.rules[name]))
    return md


def _first_h1(tokens: List[Token]) -> Optional[str]:
    for index, token in enumerate(tokens):
        if token.type == "heading_open" and token.tag == "h1":
            children = tokens[index + 1].children or []
            text = "".join(c.content for c in children if c.type in ("text", "code_inline"))
            return text.strip() or None
    return None


def render_markdown(
    md_content: str,
    language: Optional[str] = None,
    breakable: FrozenSet[int] = frozenset(),
) -> Tuple[str, str, Optional[str]]:
    """Markdown -> (HTML-Body, Sprache, Titel aus der ersten h1 oder None).

    breakable: Nummern der Tabellen/Codeblöcke, die umbrechen dürfen.
    """
    language = language if language in SUPPORTED_LANGUAGES else detect_language(md_content)
    parser = _parser(language)
    env: dict = {"md2pdf_breakable": breakable}
    tokens = parser.parse(md_content, env)
    body = parser.renderer.render(tokens, parser.options, env)
    return body, language, _first_h1(tokens)


def _build_html(body: str, title: str, language: str, config: PDFConfig) -> str:
    footer_parts = []
    if config.show_date:
        footer_parts.append(f"<p>Generiert am {config.format_date(language)}</p>")
    if config.show_branding:
        footer_parts.append('<p class="tagline"><strong>md2PDF</strong></p>')

    footer_html = "\n        ".join(footer_parts)

    return f"""<!DOCTYPE html>
<html lang="{language}">
<head>
    <meta charset="UTF-8">
    <title>{html.escape(title)}</title>
</head>
<body>
    {body}
    <div class="document-footer">
        {footer_html}
    </div>
</body>
</html>"""


def markdown_to_pdf(
    md_content: str,
    title: Optional[str] = None,
    config: Optional[PDFConfig] = None,
    extra_css: Optional[str] = None,
    css_path: Optional[Path] = None
) -> bytes:
    """Konvertiert Markdown zu PDF.

    Externe Ressourcen lädt ausschließlich der SafeURLFetcher (siehe
    url_fetcher.py); jede Stelle, die WeasyPrint Inhalte übergibt, muss ihn
    mitbekommen.
    """
    from weasyprint import HTML, CSS
    from url_fetcher import SafeURLFetcher

    config = config or PDFConfig()
    fetcher = SafeURLFetcher()

    stylesheets = []

    # CSS laden
    if css_path is None:
        css_path = Path(__file__).parent / "pdf_style.css"

    if css_path.exists():
        stylesheets.append(CSS(filename=str(css_path), url_fetcher=fetcher))

    if extra_css:
        stylesheets.append(CSS(string=extra_css, url_fetcher=fetcher))

    def render(breakable: FrozenSet[int]):
        body, language, h1_title = render_markdown(md_content, config.language, breakable)
        html_content = _build_html(body, title or h1_title or "Document", language, config)
        html_doc = HTML(string=html_content, url_fetcher=fetcher)
        return html_doc.render(stylesheets=stylesheets or None)

    document = render(frozenset())
    spanning = _blocks_spanning_pages(document)
    if spanning:
        document = render(frozenset(spanning))
    return document.write_pdf()


def _blocks_spanning_pages(document) -> set:
    """Nummern der Tabellen/Codeblöcke, deren Start- und Endmarker auf
    verschiedenen Seiten liegen."""
    start_page, end_page = {}, {}
    for page_number, page in enumerate(document.pages):
        for name in page.anchors:
            match = _BLOCK_ANCHOR.fullmatch(name)
            if not match:
                continue
            block = int(match.group(1))
            if match.group(2):
                end_page.setdefault(block, page_number)
            else:
                start_page.setdefault(block, page_number)
    return {block for block, page in start_page.items() if end_page.get(block, page) != page}
