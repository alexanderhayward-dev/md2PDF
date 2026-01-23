"""
md2PDF - Markdown to PDF Converter
==================================

Hochwertige PDF-Generierung aus Markdown mit:
- Professionelles Layout (Conference Paper Style)
- Tabellen-Support
- Automatische Formatierung von Literaturverzeichnissen
- Executive Summary Boxen
- Konfigurierbare Fußzeilen und Branding

Abhängigkeiten:
    pip install weasyprint markdown

Für macOS zusätzlich:
    brew install pango cairo gdk-pixbuf libffi

Usage:
    from converter import markdown_to_pdf
    
    pdf_bytes = markdown_to_pdf(markdown_content, title="Mein Dokument")
    
    with open("output.pdf", "wb") as f:
        f.write(pdf_bytes)
"""

import re
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

import markdown

# Pfad zum CSS Template (im gleichen Ordner wie dieses Skript)
SCRIPT_DIR = Path(__file__).parent
DEFAULT_CSS_PATH = SCRIPT_DIR / "pdf_style.css"

# Deutsche Monatsnamen (anpassbar)
GERMAN_MONTHS = {
    1: "Januar", 2: "Februar", 3: "März", 4: "April",
    5: "Mai", 6: "Juni", 7: "Juli", 8: "August",
    9: "September", 10: "Oktober", 11: "November", 12: "Dezember"
}

# Englische Monatsnamen als Alternative
ENGLISH_MONTHS = {
    1: "January", 2: "February", 3: "March", 4: "April",
    5: "May", 6: "June", 7: "July", 8: "August",
    9: "September", 10: "October", 11: "November", 12: "December"
}


class PDFConfig:
    """Konfiguration für die PDF-Generierung."""
    
    def __init__(
        self,
        branding_name: str = "md2PDF",
        branding_tagline: str = "Professional Document Generation",
        language: str = "de",  # "de" oder "en"
        css_path: Optional[Path] = None,
        show_date: bool = True,
        show_branding: bool = True,
    ):
        self.branding_name = branding_name
        self.branding_tagline = branding_tagline
        self.language = language
        self.css_path = css_path or DEFAULT_CSS_PATH
        self.show_date = show_date
        self.show_branding = show_branding
    
    def get_months(self) -> Dict[int, str]:
        """Gibt Monatsnamen in der konfigurierten Sprache zurück."""
        return GERMAN_MONTHS if self.language == "de" else ENGLISH_MONTHS
    
    def format_date(self, dt: Optional[datetime] = None) -> str:
        """Formatiert ein Datum in der konfigurierten Sprache."""
        dt = dt or datetime.now()
        months = self.get_months()
        
        if self.language == "de":
            return f"{dt.day}. {months[dt.month]} {dt.year}"
        else:
            return f"{months[dt.month]} {dt.day}, {dt.year}"


def _wrap_executive_summary(md_content: str) -> str:
    """
    Wrappe die Executive Summary in einen Container für besseres Styling.
    
    Sucht nach "## Executive Summary" und wrappt den Inhalt bis zur
    nächsten H2-Überschrift in ein div.
    """
    pattern = r'(## Executive Summary\s*\n)(.*?)((?=\n---|\n## ))'
    
    def wrapper(match):
        header = match.group(1)
        content = match.group(2)
        return f'{header}<div class="executive-summary">\n\n{content}\n\n</div>\n'
    
    return re.sub(pattern, wrapper, md_content, flags=re.DOTALL | re.IGNORECASE)


def _format_bibliography(md_content: str) -> str:
    """
    Formatiere das Literaturverzeichnis - jede Referenz als eigener Absatz.
    
    Unterstützt:
    - ## Literaturverzeichnis (Deutsch)
    - ## References (Englisch)
    - ## Bibliography (Englisch)
    """
    patterns = [
        r'(## Literaturverzeichnis\s*\n)(.*?)$',
        r'(## References\s*\n)(.*?)$',
        r'(## Bibliography\s*\n)(.*?)$',
    ]
    
    def format_reference(line: str) -> str:
        """Formatiere eine einzelne Referenz-Zeile mit korrektem Markdown-Link."""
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
    """Extrahiert den Titel aus der ersten H1-Überschrift."""
    h1_match = re.search(r'^#\s+(.+)$', md_content, re.MULTILINE)
    if h1_match:
        return h1_match.group(1).strip()
    return fallback


def _build_html(
    md_content: str,
    title: str,
    config: PDFConfig
) -> str:
    """
    Konvertiert Markdown zu vollständigem HTML-Dokument.
    """
    # Markdown vorverarbeiten
    md_content = _wrap_executive_summary(md_content)
    md_content = _format_bibliography(md_content)
    
    # Markdown zu HTML
    md_converter = markdown.Markdown(
        extensions=['tables', 'fenced_code', 'toc', 'smarty', 'md_in_html']
    )
    html_body = md_converter.convert(md_content)
    
    # Footer bauen
    footer_parts = []
    if config.show_date:
        footer_parts.append(f'<p>Generiert am {config.format_date()}</p>')
    if config.show_branding:
        footer_parts.append(
            f'<p class="tagline"><strong>{config.branding_name}</strong> — {config.branding_tagline}</p>'
        )
    
    footer_html = '\n        '.join(footer_parts)
    
    html_content = f"""<!DOCTYPE html>
<html lang="{config.language}">
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
</head>
<body>
    {html_body}
    <div class="document-footer">
        {footer_html}
    </div>
</body>
</html>"""
    
    return html_content


def markdown_to_pdf(
    md_content: str,
    title: Optional[str] = None,
    config: Optional[PDFConfig] = None,
    extra_css: Optional[str] = None
) -> bytes:
    """
    Konvertiert Markdown zu PDF.
    
    Args:
        md_content: Der Markdown-Inhalt
        title: Optionaler Titel (wird aus H1 extrahiert wenn nicht gegeben)
        config: Optionale PDFConfig für Anpassungen
        extra_css: Optionales zusätzliches CSS (überschreibt Basis-Styles)
    
    Returns:
        PDF als bytes
    
    Raises:
        ImportError: Wenn WeasyPrint nicht installiert ist
        OSError: Wenn WeasyPrint-Abhängigkeiten fehlen (pango, cairo, etc.)
    
    Example:
        >>> pdf = markdown_to_pdf("# Hello World\n\nThis is a test.")
        >>> with open("output.pdf", "wb") as f:
        ...     f.write(pdf)
    """
    from weasyprint import HTML, CSS
    
    config = config or PDFConfig()
    title = title or _extract_title(md_content)
    
    html_content = _build_html(md_content, title, config)
    
    # CSS laden
    stylesheets = []
    if config.css_path and config.css_path.exists():
        stylesheets.append(CSS(filename=str(config.css_path)))
    
    # Extra CSS für Benutzer-Einstellungen
    if extra_css:
        stylesheets.append(CSS(string=extra_css))
    
    html_doc = HTML(string=html_content)
    return html_doc.write_pdf(stylesheets=stylesheets if stylesheets else None)


def convert_file(
    input_path: str,
    output_path: Optional[str] = None,
    config: Optional[PDFConfig] = None
) -> str:
    """
    Konvertiert eine Markdown-Datei zu PDF.
    
    Args:
        input_path: Pfad zur .md Datei
        output_path: Optionaler Ausgabepfad (default: input_path mit .pdf)
        config: Optionale PDFConfig
    
    Returns:
        Pfad zur generierten PDF-Datei
    
    Example:
        >>> convert_file("article.md")
        'article.pdf'
        >>> convert_file("article.md", "output/article.pdf")
        'output/article.pdf'
    """
    input_path = Path(input_path)
    
    if not input_path.exists():
        raise FileNotFoundError(f"Datei nicht gefunden: {input_path}")
    
    output_path = Path(output_path) if output_path else input_path.with_suffix('.pdf')
    
    # Markdown lesen
    md_content = input_path.read_text(encoding='utf-8')
    
    # PDF generieren
    pdf_bytes = markdown_to_pdf(md_content, config=config)
    
    # PDF schreiben
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(pdf_bytes)
    
    return str(output_path)


# =============================================================================
# CLI (optional)
# =============================================================================

def main():
    """Einfaches CLI für schnelle Konvertierung."""
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python converter.py <input.md> [output.pdf]")
        print("\nOptionen können über Umgebungsvariablen gesetzt werden:")
        print("  MD2PDF_BRANDING_NAME    - Name in der Fußzeile")
        print("  MD2PDF_BRANDING_TAGLINE - Tagline in der Fußzeile")
        print("  MD2PDF_LANGUAGE         - 'de' oder 'en'")
        sys.exit(1)
    
    import os
    
    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    
    # Config aus Umgebungsvariablen
    config = PDFConfig(
        branding_name=os.environ.get('MD2PDF_BRANDING_NAME', 'md2PDF'),
        branding_tagline=os.environ.get('MD2PDF_BRANDING_TAGLINE', 'Professional Document Generation'),
        language=os.environ.get('MD2PDF_LANGUAGE', 'de'),
    )
    
    try:
        result = convert_file(input_path, output_path, config)
        print(f"✓ PDF erstellt: {result}")
    except Exception as e:
        print(f"✗ Fehler: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
