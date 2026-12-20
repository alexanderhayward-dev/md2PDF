"""
md2PDF Web Converter
====================
Angepasste Version für die Web-Anwendung.
"""

import html
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict

import markdown


class PDFConfig:
    """Konfiguration für die PDF-Generierung."""
    
    def __init__(
        self,
        language: str = "de",
        show_date: bool = False,
        show_branding: bool = False,
    ):
        self.language = language
        self.show_date = show_date
        self.show_branding = show_branding
    
    def get_months(self) -> Dict[int, str]:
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
        return german if self.language == "de" else english
    
    def format_date(self, dt: Optional[datetime] = None) -> str:
        dt = dt or datetime.now()
        months = self.get_months()
        if self.language == "de":
            return f"{dt.day}. {months[dt.month]} {dt.year}"
        return f"{months[dt.month]} {dt.day}, {dt.year}"


def _wrap_executive_summary(md_content: str) -> str:
    pattern = r'(## Executive Summary\s*\n)(.*?)((?=\n---|\n## ))'
    
    def wrapper(match):
        header = match.group(1)
        content = match.group(2)
        return f'{header}<div class="executive-summary">\n\n{content}\n\n</div>\n'
    
    return re.sub(pattern, wrapper, md_content, flags=re.DOTALL | re.IGNORECASE)


def _format_bibliography(md_content: str) -> str:
    patterns = [
        r'(## Literaturverzeichnis\s*\n)(.*?)$',
        r'(## References\s*\n)(.*?)$',
        r'(## Bibliography\s*\n)(.*?)$',
    ]
    
    def format_reference(line: str) -> str:
        url_pattern = r'(https?://[^\s]+)'
        def make_link(match):
            url = match.group(1)
            clean_url = url.rstrip('.,;:')
            trailing = url[len(clean_url):]
            return f'<{clean_url}>{trailing}'
        return re.sub(url_pattern, make_link, line)
    
    def formatter(match):
        header = match.group(1)
        content = match.group(2)
        lines = content.split('\n')
        formatted_lines = []
        for line in lines:
            line = line.strip()
            if line and re.match(r'^\[\d+\]', line):
                formatted_line = format_reference(line)
                formatted_lines.append(f'\n{formatted_line}\n')
            elif line:
                formatted_lines.append(line)
        return f'{header}\n' + '\n'.join(formatted_lines)
    
    for pattern in patterns:
        md_content = re.sub(pattern, formatter, md_content, flags=re.DOTALL | re.IGNORECASE)
    
    return md_content


def _extract_title(md_content: str, fallback: str = "Document") -> str:
    h1_match = re.search(r'^#\s+(.+)$', md_content, re.MULTILINE)
    if h1_match:
        return h1_match.group(1).strip()
    return fallback


def _build_html(md_content: str, title: str, config: PDFConfig) -> str:
    md_content = _wrap_executive_summary(md_content)
    md_content = _format_bibliography(md_content)
    
    md_converter = markdown.Markdown(
        extensions=['tables', 'fenced_code', 'toc', 'smarty', 'md_in_html']
    )
    html_body = md_converter.convert(md_content)
    
    footer_parts = []
    if config.show_date:
        footer_parts.append(f'<p>Generiert am {config.format_date()}</p>')
    if config.show_branding:
        footer_parts.append('<p class="tagline"><strong>md2PDF</strong></p>')
    
    footer_html = '\n        '.join(footer_parts)
    
    return f"""<!DOCTYPE html>
<html lang="{config.language}">
<head>
    <meta charset="UTF-8">
    <title>{html.escape(title)}</title>
</head>
<body>
    {html_body}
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
    title = title or _extract_title(md_content)
    fetcher = SafeURLFetcher()

    html_content = _build_html(md_content, title, config)

    stylesheets = []

    # CSS laden
    if css_path is None:
        css_path = Path(__file__).parent / "pdf_style.css"

    if css_path.exists():
        stylesheets.append(CSS(filename=str(css_path), url_fetcher=fetcher))

    if extra_css:
        stylesheets.append(CSS(string=extra_css, url_fetcher=fetcher))

    html_doc = HTML(string=html_content, url_fetcher=fetcher)
    return html_doc.write_pdf(stylesheets=stylesheets if stylesheets else None)
