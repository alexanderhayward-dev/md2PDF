# md2PDF

<p align="center">
  <img src="icon/icon8.png" alt="md2PDF Icon" width="128" height="128">
</p>

<h3 align="center">Markdown → PDF Konverter für macOS</h3>

<p align="center">
  Eine moderne Desktop-App für hochwertige PDF-Generierung aus Markdown.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-macOS-blue" alt="Platform">
  <img src="https://img.shields.io/badge/Python-3.11+-green" alt="Python">
  <img src="https://img.shields.io/badge/License-MIT-yellow" alt="License">
</p>

---

> **md2PDF Web:** Neben der Mac-App gibt es einen Webdienst mit Editor und JSON-API
> (Ordner [`web/`](web/), live unter [md2pdf.hayone.dev](https://md2pdf.hayone.dev)).
> Technische Details, API und Deployment: [AGENTS.md](AGENTS.md).

---

## ⬇️ Download

**[📦 md2PDF.app herunterladen](../../releases/latest)** (macOS, Apple Silicon)

Oder im Repository: `dist/md2PDF.app`

> **Hinweis:** Für den PDF-Export werden System-Bibliotheken benötigt:
> ```bash
> brew install pango cairo gdk-pixbuf libffi
> ```

---

## ✨ Features

- **Live-Preview** — Sieh deine Änderungen in Echtzeit
- **Professionelles PDF-Layout** — Conference Paper Style mit korrekten Seitenumbrüchen
- **Tabellen** werden korrekt dargestellt (anders als bei vielen anderen Konvertern!)
- **Literaturverzeichnis** automatisch formatiert mit klickbaren Links
- **Executive Summary** Box mit Highlighting
- **Dark/Light Mode** — Augenschonend arbeiten (Dark Mode ist Standard)
- **Drag & Drop** — Markdown-Dateien einfach auf die App ziehen
- **Konfigurierbar** — Schriftart und Textgröße anpassbar

---

## 🖥️ Screenshot

![md2PDF Screenshot](screenshot.png)

---

## 🚀 Schnellstart

### Fertige App nutzen

1. `md2PDF.app` aus dem `dist/` Ordner kopieren (oder von Releases herunterladen)
2. In den Programme-Ordner verschieben
3. Starten und loslegen!

### Aus Quellcode starten

```bash
# System-Bibliotheken (einmalig)
brew install pango cairo gdk-pixbuf libffi python@3.11

# Python Dependencies
python3.11 -m pip install -r requirements.txt

# App starten
python3.11 app.py
```

---

## 📖 Verwendung

### GUI

1. **Markdown schreiben** — Im linken Editor
2. **Live-Preview** — Rechts siehst du das formatierte Ergebnis
3. **PDF exportieren** — Klick auf "📄 PDF" oder `Cmd+E`
4. **Dateien öffnen** — 📂 Button oder Drag & Drop

### Einstellungen

| Option | Beschreibung |
|--------|--------------|
| Schriftart | Georgia, Times New Roman, Helvetica, Arial, Palatino, Charter |
| Textgröße | 10-20pt |

### Tastaturkürzel

| Kürzel | Aktion |
|--------|--------|
| `Cmd+O` | Datei öffnen |
| `Cmd+S` | Speichern |
| `Cmd+Shift+S` | Speichern unter |
| `Cmd+E` | PDF exportieren |
| `Cmd+T` | Dark/Light Mode wechseln |
| `Cmd+Z` | Rückgängig |
| `Cmd+Shift+Z` | Wiederholen |

---

## 🔧 App selbst bauen

```bash
# PyInstaller verwenden
python3.11 -m pip install pyinstaller

# App bauen
python3.11 -m PyInstaller --name "md2PDF" \
  --windowed \
  --icon icon.icns \
  --add-data "pdf_style.css:." \
  --add-data "converter.py:." \
  --add-data "icon:icon" \
  --hidden-import PySide6.QtWebEngineWidgets \
  --hidden-import PySide6.QtWebEngineCore \
  --hidden-import markdown \
  --hidden-import weasyprint \
  app.py

# Die fertige App liegt dann in: dist/md2PDF.app
```

---

## 🐍 Konverter-API (Programmatisch)

Der PDF-Konverter kann auch als Python-Modul verwendet werden:

```python
from converter import markdown_to_pdf, convert_file, PDFConfig

# Einfache Konvertierung
md_content = """
# Mein Dokument

## Executive Summary

Dies ist eine Zusammenfassung.

## Inhalt

Hier kommt der Text...
"""

pdf_bytes = markdown_to_pdf(md_content)
with open("output.pdf", "wb") as f:
    f.write(pdf_bytes)
```

### CLI

```bash
python converter.py input.md output.pdf
```

---

## 📁 Projektstruktur

```
md2PDF/
├── app.py           # GUI-Anwendung (PySide6)
├── converter.py     # PDF-Konvertierungslogik (WeasyPrint)
├── pdf_style.css    # PDF-Stylesheet
├── icon/            # App-Icons (Light/Dark Mode)
├── icon.icns        # macOS App-Icon
├── requirements.txt # Python Dependencies
├── dist/            # Fertige .app
│   └── md2PDF.app
└── README.md
```

---

## ❓ Troubleshooting

### PDF-Export funktioniert nicht

Die System-Bibliotheken müssen installiert sein:

```bash
brew install pango cairo gdk-pixbuf libffi
```

### App startet nicht

```bash
# Abhängigkeiten prüfen
python3.11 -c "from PySide6.QtWidgets import QApplication; print('PySide6 OK')"
python3.11 -c "from PySide6.QtWebEngineWidgets import QWebEngineView; print('WebEngine OK')"
python3.11 -c "import weasyprint; print('WeasyPrint OK')"
```

### WeasyPrint-Fehler

```bash
# Homebrew Python verwenden
brew install python@3.11
/opt/homebrew/bin/python3.11 -m pip install weasyprint
```

---

## 📄 Lizenz

MIT License — Frei verwendbar.

---

<p align="center">
  <b>md2PDF</b> — powered by hayONE
</p>
