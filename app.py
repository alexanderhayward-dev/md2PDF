#!/usr/bin/env python3
"""
md2PDF - Markdown to PDF Desktop App
=====================================

Eine moderne macOS Desktop-App für hochwertige PDF-Generierung aus Markdown.

Abhängigkeiten:
    pip install -r requirements.txt
    
Für macOS zusätzlich:
    brew install pango cairo gdk-pixbuf libffi
"""

import sys
import os
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QTextEdit, QLabel, QPushButton, QComboBox, QSlider,
    QFileDialog, QMessageBox, QFrame, QSizePolicy, QSpacerItem
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtCore import Qt, QTimer, QSize, Signal, QUrl
from PySide6.QtGui import (
    QFont, QFontDatabase, QIcon, QAction, QKeySequence,
    QPalette, QColor, QDragEnterEvent, QDropEvent, QPixmap
)

import markdown

# Import des bewährten Konverters
from converter import markdown_to_pdf, PDFConfig, DEFAULT_CSS_PATH

# =============================================================================
# Konstanten & Styling
# =============================================================================

APP_NAME = "md2PDF"
APP_TITLE = "md2PDF - powered by hayONE"
APP_VERSION = "1.0.0"

# Farben - angepasst an Icon (Blau/Rot Gradient)
COLORS = {
    'light': {
        'bg': '#f8f9fc',
        'sidebar': '#ffffff',
        'editor_bg': '#ffffff',
        'preview_bg': '#ffffff',
        'text': '#1a1a2e',
        'text_secondary': '#6b7280',
        'accent': '#3b82f6',           # Schönes Blau wie im Icon
        'accent_hover': '#2563eb',
        'accent_secondary': '#d62229', # Klassisches PDF-Rot
        'accent_secondary_hover': '#b91c22',
        'border': '#e5e7eb',
        'button_bg': '#f3f4f6',
        'success': '#22c55e',
        'warning': '#f59e0b',
        'gradient_start': '#60a5fa',   # Hellblau
        'gradient_end': '#f87171',     # Hellrot
    },
    'dark': {
        'bg': '#0f172a',               # Tiefes Blau-Schwarz
        'sidebar': '#1e293b',          # Dunkles Schieferblau
        'editor_bg': '#0f172a',
        'preview_bg': '#1e293b',
        'text': '#f1f5f9',
        'text_secondary': '#94a3b8',
        'accent': '#60a5fa',           # Helleres Blau für Dark Mode
        'accent_hover': '#93c5fd',
        'accent_secondary': '#e63946', # Klassisches PDF-Rot (Dark Mode)
        'accent_secondary_hover': '#f87171',
        'border': '#334155',
        'button_bg': '#334155',
        'success': '#4ade80',
        'warning': '#fbbf24',
        'gradient_start': '#3b82f6',
        'gradient_end': '#ef4444',
    }
}

# Standard Markdown für neue Dokumente
DEFAULT_MARKDOWN = """# Willkommen bei md2PDF

Schreibe hier deinen **Markdown**-Text und sieh die *Live-Vorschau* rechts.

## Features

- Professionelles PDF-Layout
- Tabellen werden korrekt dargestellt
- Automatische Seitenumbrüche
- Executive Summary Boxen
- Literaturverzeichnis-Formatierung

## Tabellen-Beispiel

| Spalte A | Spalte B | Spalte C |
|----------|----------|----------|
| Zeile 1  | Wert     | 100      |
| Zeile 2  | Wert     | 200      |
| Zeile 3  | Wert     | 300      |

## Code-Beispiel

```python
def hello_world():
    print("Hello, md2PDF!")
```

---

Klicke auf **PDF** um das Dokument zu exportieren.
"""


def get_stylesheet(theme: str = 'light') -> str:
    """Generiert das Qt-Stylesheet für das gewählte Theme."""
    c = COLORS[theme]
    
    return f"""
        QMainWindow {{
            background-color: {c['bg']};
        }}
        
        QWidget#sidebar {{
            background-color: {c['sidebar']};
            border-right: 1px solid {c['border']};
        }}
        
        QLabel {{
            color: {c['text']};
            font-size: 13px;
        }}
        
        QLabel#appTitle {{
            color: {c['accent']};
            font-size: 22px;
            font-weight: 800;
            padding: 8px 0;
            letter-spacing: -0.5px;
        }}
        
        QLabel#sectionLabel {{
            color: {c['text_secondary']};
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 1px;
            padding-top: 12px;
        }}
        
        QPushButton {{
            background-color: {c['button_bg']};
            color: {c['text']};
            border: none;
            border-radius: 8px;
            padding: 10px 16px;
            font-size: 13px;
            font-weight: 500;
        }}
        
        QPushButton:hover {{
            background-color: {c['border']};
        }}
        
        QPushButton#exportPdf {{
            background-color: {c['accent_secondary']};
            color: white;
            font-weight: 600;
            font-size: 14px;
        }}
        
        QPushButton#exportPdf:hover {{
            background-color: {c['accent_secondary_hover']};
        }}
        
        QPushButton#clearBtn, QPushButton#iconBtn {{
            background-color: transparent;
            border: 1px solid {c['border']};
            border-radius: 8px;
            min-width: 44px;
            max-width: 44px;
            min-height: 36px;
            font-size: 18px;
        }}
        
        QComboBox {{
            background-color: {c['button_bg']};
            color: {c['text']};
            border: 1px solid {c['border']};
            border-radius: 6px;
            padding: 6px 12px;
            font-size: 13px;
        }}
        
        QComboBox::drop-down {{
            border: none;
            width: 20px;
        }}
        
        QComboBox QAbstractItemView {{
            background-color: {c['sidebar']};
            color: {c['text']};
            selection-background-color: {c['accent']};
            border: 1px solid {c['border']};
            border-radius: 6px;
        }}
        
        QSlider::groove:horizontal {{
            border: none;
            height: 4px;
            background: {c['border']};
            border-radius: 2px;
        }}
        
        QSlider::handle:horizontal {{
            background: {c['accent']};
            width: 16px;
            height: 16px;
            margin: -6px 0;
            border-radius: 8px;
        }}
        
        QSlider::sub-page:horizontal {{
            background: {c['accent']};
            border-radius: 2px;
        }}
        
        QTextEdit {{
            background-color: {c['editor_bg']};
            color: {c['text']};
            border: none;
            font-family: 'SF Mono', 'Monaco', 'Menlo', 'Consolas', monospace;
            font-size: 13px;
            padding: 16px;
            selection-background-color: {c['accent']};
        }}
        
        QTextEdit#markdownEditor {{
            border-right: 1px solid {c['border']};
        }}
        
        QSplitter::handle {{
            background-color: {c['border']};
            width: 1px;
        }}
        
        QFrame#editorContainer {{
            background-color: {c['editor_bg']};
            border: none;
        }}
        
        QWebEngineView {{
            background-color: {c['preview_bg']};
        }}
    """


def get_preview_css(theme: str = 'light') -> str:
    """CSS für die HTML-Preview im WebEngineView."""
    c = COLORS[theme]
    
    return f"""
        body {{
            font-family: 'Georgia', 'Times New Roman', serif;
            font-size: 14px;
            line-height: 1.7;
            color: {c['text']};
            background-color: {c['preview_bg']};
            padding: 32px 40px;
            max-width: 800px;
            margin: 0 auto;
        }}
        
        h1, h2, h3, h4, h5, h6 {{
            font-family: -apple-system, BlinkMacSystemFont, 'Helvetica Neue', sans-serif;
            font-weight: 600;
            color: {c['text']};
            margin-top: 1.5em;
            margin-bottom: 0.5em;
        }}
        
        h1 {{
            font-size: 28px;
            border-bottom: 2px solid {c['border']};
            padding-bottom: 8px;
            margin-top: 0;
        }}
        
        h2 {{
            font-size: 20px;
            border-bottom: 1px solid {c['border']};
            padding-bottom: 4px;
        }}
        
        h3 {{
            font-size: 16px;
        }}
        
        p {{
            margin: 0 0 1em 0;
        }}
        
        strong {{
            font-weight: 700;
            color: {c['text']};
        }}
        
        em {{
            font-style: italic;
        }}
        
        ul, ol {{
            margin: 1em 0;
            padding-left: 24px;
        }}
        
        li {{
            margin-bottom: 4px;
        }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 16px 0;
            font-size: 13px;
        }}
        
        th {{
            background-color: {c['button_bg']};
            font-weight: 600;
            text-align: left;
            padding: 10px 12px;
            border: 1px solid {c['border']};
        }}
        
        td {{
            padding: 8px 12px;
            border: 1px solid {c['border']};
        }}
        
        tr:nth-child(even) {{
            background-color: {c['bg'] if theme == 'light' else c['sidebar']};
        }}
        
        code {{
            font-family: 'SF Mono', 'Monaco', 'Menlo', monospace;
            font-size: 12px;
            background-color: {c['button_bg']};
            padding: 2px 6px;
            border-radius: 4px;
            color: {'#d14' if theme == 'light' else '#ff6b6b'};
        }}
        
        pre {{
            font-family: 'SF Mono', 'Monaco', 'Menlo', monospace;
            font-size: 12px;
            background-color: {c['bg'] if theme == 'light' else '#1a1a1a'};
            border: 1px solid {c['border']};
            border-left: 3px solid {c['accent']};
            padding: 12px 16px;
            margin: 16px 0;
            overflow-x: auto;
            border-radius: 4px;
        }}
        
        pre code {{
            background: none;
            padding: 0;
            color: inherit;
        }}
        
        blockquote {{
            margin: 16px 0;
            padding: 12px 20px;
            border-left: 4px solid {c['accent']};
            background-color: {c['bg'] if theme == 'light' else c['sidebar']};
            font-style: italic;
            color: {c['text_secondary']};
        }}
        
        hr {{
            border: none;
            border-top: 1px solid {c['border']};
            margin: 24px 0;
        }}
        
        a {{
            color: {c['accent']};
            text-decoration: none;
        }}
        
        a:hover {{
            text-decoration: underline;
        }}
        
        .executive-summary {{
            background-color: {c['bg'] if theme == 'light' else c['sidebar']};
            border: 1px solid {c['border']};
            border-left: 4px solid {c['accent']};
            padding: 16px 20px;
            margin: 16px 0;
            border-radius: 4px;
        }}
    """


# =============================================================================
# Haupt-App
# =============================================================================

class Md2PdfApp(QMainWindow):
    """Hauptfenster der md2PDF Anwendung."""
    
    def __init__(self):
        super().__init__()
        
        self.current_file: Optional[Path] = None
        self.theme = 'dark'  # Dark Mode als Standard
        self._last_saved_content: str = ""  # Für Änderungs-Tracking
        self.update_timer = QTimer()
        self.update_timer.setSingleShot(True)
        self.update_timer.timeout.connect(self._update_preview)
        
        self._setup_ui()
        self._setup_menu()
        self._connect_signals()
        self._apply_theme()
        
        # Initiale Preview
        self.editor.setPlainText(DEFAULT_MARKDOWN)
        self._last_saved_content = DEFAULT_MARKDOWN
        
        # Drag & Drop aktivieren
        self.setAcceptDrops(True)
    
    def _setup_ui(self):
        """Erstellt das UI-Layout."""
        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(1200, 700)
        self.resize(1400, 850)
        
        # Zentrales Widget
        central = QWidget()
        self.setCentralWidget(central)
        
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # === Sidebar ===
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(260)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(20, 20, 20, 20)
        sidebar_layout.setSpacing(12)
        
        # Header mit Icon und Titel
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)
        
        # App Icon (wird je nach Theme gewechselt)
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(42, 42)
        self._update_app_icon()
        header_layout.addWidget(self.icon_label)
        
        title = QLabel(APP_NAME)
        title.setObjectName("appTitle")
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        sidebar_layout.addLayout(header_layout)
        
        # Export Section
        export_label = QLabel("EXPORT ALS")
        export_label.setObjectName("sectionLabel")
        sidebar_layout.addWidget(export_label)
        
        export_layout = QHBoxLayout()
        export_layout.setSpacing(8)
        
        self.pdf_btn = QPushButton("📄 PDF")
        self.pdf_btn.setObjectName("exportPdf")
        self.pdf_btn.clicked.connect(self._export_pdf)
        export_layout.addWidget(self.pdf_btn)
        
        sidebar_layout.addLayout(export_layout)
        
        # File Section
        file_layout = QHBoxLayout()
        file_layout.setSpacing(8)
        
        self.open_btn = QPushButton("📂")
        self.open_btn.setToolTip("Markdown-Datei öffnen")
        self.open_btn.setObjectName("iconBtn")
        self.open_btn.clicked.connect(self._open_file)
        file_layout.addWidget(self.open_btn)
        
        self.save_btn = QPushButton("💾")
        self.save_btn.setToolTip("Speichern")
        self.save_btn.setObjectName("iconBtn")
        self.save_btn.clicked.connect(self._save_file_dialog)
        file_layout.addWidget(self.save_btn)
        
        self.clear_btn = QPushButton("🗑")
        self.clear_btn.setObjectName("clearBtn")
        self.clear_btn.setToolTip("Dokument zurücksetzen")
        self.clear_btn.clicked.connect(self._clear_document)
        file_layout.addWidget(self.clear_btn)
        
        sidebar_layout.addLayout(file_layout)
        
        # Styling Section
        style_label = QLabel("EINSTELLUNGEN")
        style_label.setObjectName("sectionLabel")
        sidebar_layout.addWidget(style_label)
        
        # Font Face
        font_row = QHBoxLayout()
        font_label = QLabel("Schriftart")
        font_row.addWidget(font_label)
        
        self.font_combo = QComboBox()
        self.font_combo.addItems([
            "Georgia", "Times New Roman", "Helvetica", 
            "Arial", "Palatino", "Charter"
        ])
        self.font_combo.currentTextChanged.connect(self._on_font_changed)
        font_row.addWidget(self.font_combo, 1)
        
        sidebar_layout.addLayout(font_row)
        
        # Text Size
        size_row = QHBoxLayout()
        size_label = QLabel("Textgröße")
        size_row.addWidget(size_label)
        
        self.size_value = QLabel("14")
        self.size_value.setFixedWidth(24)
        size_row.addWidget(self.size_value)
        
        self.size_slider = QSlider(Qt.Horizontal)
        self.size_slider.setMinimum(10)
        self.size_slider.setMaximum(20)
        self.size_slider.setValue(14)
        self.size_slider.valueChanged.connect(self._on_size_changed)
        size_row.addWidget(self.size_slider, 1)
        
        sidebar_layout.addLayout(size_row)
        
        # Spacer
        sidebar_layout.addStretch()
        
        main_layout.addWidget(sidebar)
        
        # === Editor + Preview Splitter ===
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(1)
        
        # Editor
        editor_container = QFrame()
        editor_container.setObjectName("editorContainer")
        editor_layout = QVBoxLayout(editor_container)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        
        self.editor = QTextEdit()
        self.editor.setObjectName("markdownEditor")
        self.editor.setAcceptRichText(False)
        self.editor.setPlaceholderText("Schreibe hier Markdown...")
        editor_layout.addWidget(self.editor)
        
        splitter.addWidget(editor_container)
        
        # Preview
        self.preview = QWebEngineView()
        self.preview.setMinimumWidth(400)
        splitter.addWidget(self.preview)
        
        # Splitter-Verhältnis 45:55
        splitter.setSizes([550, 650])
        
        main_layout.addWidget(splitter, 1)
    
    def _setup_menu(self):
        """Erstellt die Menüleiste."""
        menubar = self.menuBar()
        
        # File Menu
        file_menu = menubar.addMenu("Datei")
        
        open_action = QAction("Öffnen...", self)
        open_action.setShortcut(QKeySequence.Open)
        open_action.triggered.connect(self._open_file)
        file_menu.addAction(open_action)
        
        save_action = QAction("Speichern", self)
        save_action.setShortcut(QKeySequence.Save)
        save_action.triggered.connect(self._save_file)
        file_menu.addAction(save_action)
        
        save_as_action = QAction("Speichern unter...", self)
        save_as_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        save_as_action.triggered.connect(self._save_file_as)
        file_menu.addAction(save_as_action)
        
        file_menu.addSeparator()
        
        export_pdf_action = QAction("Als PDF exportieren...", self)
        export_pdf_action.setShortcut(QKeySequence("Ctrl+E"))
        export_pdf_action.triggered.connect(self._export_pdf)
        file_menu.addAction(export_pdf_action)
        
        # Edit Menu
        edit_menu = menubar.addMenu("Bearbeiten")
        
        undo_action = QAction("Rückgängig", self)
        undo_action.setShortcut(QKeySequence.Undo)
        undo_action.triggered.connect(self.editor.undo)
        edit_menu.addAction(undo_action)
        
        redo_action = QAction("Wiederholen", self)
        redo_action.setShortcut(QKeySequence.Redo)
        redo_action.triggered.connect(self.editor.redo)
        edit_menu.addAction(redo_action)
        
        # View Menu
        view_menu = menubar.addMenu("Darstellung")
        
        toggle_theme_action = QAction("Dark/Light Mode", self)
        toggle_theme_action.setShortcut(QKeySequence("Ctrl+T"))
        toggle_theme_action.triggered.connect(self._toggle_theme)
        view_menu.addAction(toggle_theme_action)
    
    def _connect_signals(self):
        """Verbindet Signale mit Slots."""
        self.editor.textChanged.connect(self._on_text_changed)
    
    def _apply_theme(self):
        """Wendet das aktuelle Theme an."""
        self.setStyleSheet(get_stylesheet(self.theme))
        self._update_app_icon()
        self._update_preview()
    
    def _update_app_icon(self):
        """Aktualisiert das App-Icon basierend auf dem Theme."""
        if self.theme == 'dark':
            icon_path = Path(__file__).parent / "icon" / "iconblack2.png"
        else:
            icon_path = Path(__file__).parent / "icon" / "icon8.png"
        
        if icon_path.exists():
            pixmap = QPixmap(str(icon_path))
            scaled_pixmap = pixmap.scaled(42, 42, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.icon_label.setPixmap(scaled_pixmap)
    
    def _show_error(self, title: str, message: str):
        """Zeigt einen schön gestylten Fehler-Dialog."""
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
        
        c = COLORS[self.theme]
        
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setMinimumWidth(400)
        dialog.setStyleSheet(f"""
            QDialog {{
                background-color: {c['sidebar']};
            }}
            QLabel {{
                color: {c['text']};
                font-size: 14px;
            }}
            QLabel#errorIcon {{
                font-size: 32px;
            }}
            QPushButton {{
                background-color: {c['accent']};
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 24px;
                font-weight: 600;
                font-size: 13px;
            }}
            QPushButton:hover {{
                background-color: {c['accent_hover']};
            }}
        """)
        
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        
        # Icon + Titel
        header = QHBoxLayout()
        icon = QLabel("⚠️")
        icon.setObjectName("errorIcon")
        header.addWidget(icon)
        
        title_label = QLabel(f"<b>{title}</b>")
        title_label.setStyleSheet(f"font-size: 16px; color: {c['text']};")
        header.addWidget(title_label)
        header.addStretch()
        layout.addLayout(header)
        
        # Message
        msg_label = QLabel(message)
        msg_label.setWordWrap(True)
        msg_label.setStyleSheet(f"color: {c['text_secondary']}; line-height: 1.5;")
        layout.addWidget(msg_label)
        
        # Button
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(dialog.accept)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)
        
        dialog.exec()
    
    def _show_confirm(self, title: str, message: str) -> bool:
        """Zeigt einen schön gestylten Bestätigungs-Dialog."""
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
        
        c = COLORS[self.theme]
        
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setMinimumWidth(400)
        dialog.setStyleSheet(f"""
            QDialog {{
                background-color: {c['sidebar']};
            }}
            QLabel {{
                color: {c['text']};
                font-size: 14px;
            }}
            QLabel#questionIcon {{
                font-size: 32px;
            }}
            QPushButton {{
                border: none;
                border-radius: 6px;
                padding: 8px 24px;
                font-weight: 500;
                font-size: 13px;
            }}
            QPushButton#confirmBtn {{
                background-color: {c['accent']};
                color: white;
            }}
            QPushButton#confirmBtn:hover {{
                background-color: {c['accent_hover']};
            }}
            QPushButton#cancelBtn {{
                background-color: {c['button_bg']};
                color: {c['text']};
            }}
            QPushButton#cancelBtn:hover {{
                background-color: {c['border']};
            }}
        """)
        
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        
        # Icon + Titel
        header = QHBoxLayout()
        icon = QLabel("❓")
        icon.setObjectName("questionIcon")
        header.addWidget(icon)
        
        title_label = QLabel(f"<b>{title}</b>")
        title_label.setStyleSheet(f"font-size: 16px; color: {c['text']};")
        header.addWidget(title_label)
        header.addStretch()
        layout.addLayout(header)
        
        # Message
        msg_label = QLabel(message)
        msg_label.setWordWrap(True)
        msg_label.setStyleSheet(f"color: {c['text_secondary']}; line-height: 1.5;")
        layout.addWidget(msg_label)
        
        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        cancel_btn = QPushButton("Abbrechen")
        cancel_btn.setObjectName("cancelBtn")
        cancel_btn.clicked.connect(dialog.reject)
        btn_layout.addWidget(cancel_btn)
        
        confirm_btn = QPushButton("Ja")
        confirm_btn.setObjectName("confirmBtn")
        confirm_btn.clicked.connect(dialog.accept)
        btn_layout.addWidget(confirm_btn)
        
        layout.addLayout(btn_layout)
        
        return dialog.exec() == QDialog.Accepted
    
    def _has_unsaved_changes(self) -> bool:
        """Prüft ob es ungespeicherte Änderungen gibt."""
        return self.editor.toPlainText() != self._last_saved_content
    
    def _check_unsaved_changes(self) -> bool:
        """
        Prüft auf ungespeicherte Änderungen und zeigt Dialog.
        Returns True wenn fortgefahren werden kann, False wenn abgebrochen.
        """
        if not self._has_unsaved_changes():
            return True
        
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
        
        c = COLORS[self.theme]
        
        dialog = QDialog(self)
        dialog.setWindowTitle("Ungespeicherte Änderungen")
        dialog.setMinimumWidth(450)
        dialog.setStyleSheet(f"""
            QDialog {{
                background-color: {c['sidebar']};
            }}
            QLabel {{
                color: {c['text']};
                font-size: 14px;
            }}
            QLabel#icon {{
                font-size: 32px;
            }}
            QPushButton {{
                border: none;
                border-radius: 6px;
                padding: 10px 16px;
                font-weight: 500;
                font-size: 13px;
            }}
            QPushButton#saveOriginal {{
                background-color: {c['accent']};
                color: white;
            }}
            QPushButton#saveOriginal:hover {{
                background-color: {c['accent_hover']};
            }}
            QPushButton#saveNew {{
                background-color: {c['button_bg']};
                color: {c['text']};
            }}
            QPushButton#saveNew:hover {{
                background-color: {c['border']};
            }}
            QPushButton#discard {{
                background-color: transparent;
                color: #e74c3c;
                border: 1px solid #e74c3c;
            }}
            QPushButton#discard:hover {{
                background-color: #e74c3c;
                color: white;
            }}
            QPushButton#cancel {{
                background-color: transparent;
                color: {c['text_secondary']};
            }}
            QPushButton#cancel:hover {{
                background-color: {c['button_bg']};
            }}
        """)
        
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        
        # Header
        header = QHBoxLayout()
        icon = QLabel("⚠️")
        icon.setObjectName("icon")
        header.addWidget(icon)
        
        title_label = QLabel("<b>Ungespeicherte Änderungen</b>")
        title_label.setStyleSheet(f"font-size: 16px; color: {c['text']};")
        header.addWidget(title_label)
        header.addStretch()
        layout.addLayout(header)
        
        # Info
        if self.current_file:
            info_text = f"Du hast Änderungen an <b>{self.current_file.name}</b> vorgenommen."
        else:
            info_text = "Du hast ungespeicherte Änderungen."
        info = QLabel(info_text)
        info.setStyleSheet(f"color: {c['text_secondary']}; line-height: 1.5;")
        info.setWordWrap(True)
        layout.addWidget(info)
        
        # Ergebnis-Variable
        result = {'action': None}
        
        # Buttons
        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(8)
        
        if self.current_file:
            save_original = QPushButton(f"📝 Original überschreiben")
            save_original.setObjectName("saveOriginal")
            save_original.clicked.connect(lambda: self._set_result_and_close(dialog, result, 'save_original'))
            btn_layout.addWidget(save_original)
        
        save_new = QPushButton("📄 Als neue Datei speichern")
        save_new.setObjectName("saveNew")
        save_new.clicked.connect(lambda: self._set_result_and_close(dialog, result, 'save_new'))
        btn_layout.addWidget(save_new)
        
        discard = QPushButton("🗑 Änderungen verwerfen")
        discard.setObjectName("discard")
        discard.clicked.connect(lambda: self._set_result_and_close(dialog, result, 'discard'))
        btn_layout.addWidget(discard)
        
        layout.addLayout(btn_layout)
        
        # Cancel
        cancel_layout = QHBoxLayout()
        cancel_layout.addStretch()
        cancel_btn = QPushButton("Abbrechen")
        cancel_btn.setObjectName("cancel")
        cancel_btn.clicked.connect(dialog.reject)
        cancel_layout.addWidget(cancel_btn)
        layout.addLayout(cancel_layout)
        
        dialog.exec()
        
        # Aktion ausführen
        if result['action'] == 'save_original':
            self._write_file(self.current_file)
            self._last_saved_content = self.editor.toPlainText()
            return True
        elif result['action'] == 'save_new':
            self._save_file_as()
            return True
        elif result['action'] == 'discard':
            return True
        else:
            return False  # Abgebrochen
    
    def _set_result_and_close(self, dialog: 'QDialog', result: dict, action: str):
        """Setzt das Ergebnis und schließt den Dialog."""
        result['action'] = action
        dialog.accept()
    
    def _toggle_theme(self):
        """Wechselt zwischen Dark und Light Mode."""
        self.theme = 'dark' if self.theme == 'light' else 'light'
        self._apply_theme()
    
    def _on_text_changed(self):
        """Handler für Textänderungen - startet Update-Timer."""
        self.update_timer.start(300)  # 300ms Debounce
    
    def _on_font_changed(self, font_name: str):
        """Handler für Schriftart-Änderung."""
        self._update_preview()
    
    def _on_size_changed(self, value: int):
        """Handler für Textgrößen-Änderung."""
        self.size_value.setText(str(value))
        self._update_preview()
    
    def _update_preview(self):
        """Aktualisiert die HTML-Preview."""
        md_content = self.editor.toPlainText()
        
        # Markdown zu HTML
        md_converter = markdown.Markdown(
            extensions=['tables', 'fenced_code', 'toc', 'smarty', 'md_in_html']
        )
        html_body = md_converter.convert(md_content)
        
        # Font und Size aus UI
        font_name = self.font_combo.currentText()
        font_size = self.size_slider.value()
        
        # Custom CSS für Preview
        preview_css = get_preview_css(self.theme)
        preview_css += f"""
            body {{
                font-family: '{font_name}', serif;
                font-size: {font_size}px;
            }}
        """
        
        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>{preview_css}</style>
</head>
<body>
    {html_body}
</body>
</html>"""
        
        self.preview.setHtml(html)
    
    def _open_file(self):
        """Öffnet eine Markdown-Datei."""
        # Prüfe auf ungespeicherte Änderungen
        if not self._check_unsaved_changes():
            return
        
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Markdown-Datei öffnen",
            str(Path.home()),
            "Markdown (*.md *.markdown *.txt);;Alle Dateien (*)"
        )
        
        if file_path:
            self._load_file(Path(file_path))
    
    def _load_file(self, path: Path):
        """Lädt eine Datei in den Editor."""
        try:
            content = path.read_text(encoding='utf-8')
            self.editor.setPlainText(content)
            self.current_file = path
            self._last_saved_content = content  # Für Änderungs-Tracking
            self.setWindowTitle(f"{APP_TITLE} — {path.name}")
        except Exception as e:
            self._show_error("Fehler", f"Datei konnte nicht geladen werden:\n{e}")
    
    def _save_file(self):
        """Speichert die aktuelle Datei."""
        if self.current_file:
            self._write_file(self.current_file)
        else:
            self._save_file_as()
    
    def _save_file_dialog(self):
        """Zeigt Speicher-Dialog mit Optionen."""
        # Wenn keine Datei geladen, direkt "Speichern unter"
        if not self.current_file:
            self._save_file_as()
            return
        
        # Dialog mit Optionen anzeigen
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
        
        c = COLORS[self.theme]
        
        dialog = QDialog(self)
        dialog.setWindowTitle("Speichern")
        dialog.setMinimumWidth(420)
        dialog.setStyleSheet(f"""
            QDialog {{
                background-color: {c['sidebar']};
            }}
            QLabel {{
                color: {c['text']};
                font-size: 14px;
            }}
            QLabel#icon {{
                font-size: 32px;
            }}
            QPushButton {{
                border: none;
                border-radius: 6px;
                padding: 10px 20px;
                font-weight: 500;
                font-size: 13px;
                min-width: 120px;
            }}
            QPushButton#overwriteBtn {{
                background-color: {c['accent']};
                color: white;
            }}
            QPushButton#overwriteBtn:hover {{
                background-color: {c['accent_hover']};
            }}
            QPushButton#newBtn {{
                background-color: {c['button_bg']};
                color: {c['text']};
            }}
            QPushButton#newBtn:hover {{
                background-color: {c['border']};
            }}
            QPushButton#cancelBtn {{
                background-color: transparent;
                color: {c['text_secondary']};
            }}
            QPushButton#cancelBtn:hover {{
                background-color: {c['button_bg']};
            }}
        """)
        
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        
        # Header
        header = QHBoxLayout()
        icon = QLabel("💾")
        icon.setObjectName("icon")
        header.addWidget(icon)
        
        title_label = QLabel("<b>Markdown speichern</b>")
        title_label.setStyleSheet(f"font-size: 16px; color: {c['text']};")
        header.addWidget(title_label)
        header.addStretch()
        layout.addLayout(header)
        
        # Info
        info = QLabel(f"Geladene Datei:\n<b>{self.current_file.name}</b>")
        info.setStyleSheet(f"color: {c['text_secondary']}; line-height: 1.5;")
        layout.addWidget(info)
        
        # Buttons
        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(8)
        
        overwrite_btn = QPushButton(f"📝 Original überschreiben")
        overwrite_btn.setObjectName("overwriteBtn")
        overwrite_btn.clicked.connect(lambda: self._do_save(dialog, overwrite=True))
        btn_layout.addWidget(overwrite_btn)
        
        new_btn = QPushButton("📄 Als neue Datei speichern")
        new_btn.setObjectName("newBtn")
        new_btn.clicked.connect(lambda: self._do_save(dialog, overwrite=False))
        btn_layout.addWidget(new_btn)
        
        layout.addLayout(btn_layout)
        
        # Cancel
        cancel_layout = QHBoxLayout()
        cancel_layout.addStretch()
        cancel_btn = QPushButton("Abbrechen")
        cancel_btn.setObjectName("cancelBtn")
        cancel_btn.clicked.connect(dialog.reject)
        cancel_layout.addWidget(cancel_btn)
        layout.addLayout(cancel_layout)
        
        dialog.exec()
    
    def _do_save(self, dialog: 'QDialog', overwrite: bool):
        """Führt das Speichern aus."""
        dialog.accept()
        if overwrite:
            self._write_file(self.current_file)
            self.setWindowTitle(f"{APP_TITLE} — ✓ Gespeichert!")
            QTimer.singleShot(2000, lambda: self.setWindowTitle(
                f"{APP_TITLE} — {self.current_file.name}" if self.current_file else APP_TITLE
            ))
        else:
            self._save_file_as()
    
    def _save_file_as(self):
        """Speichert unter neuem Namen."""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Markdown-Datei speichern",
            str(Path.home() / "document.md"),
            "Markdown (*.md);;Alle Dateien (*)"
        )
        
        if file_path:
            path = Path(file_path)
            if not path.suffix:
                path = path.with_suffix('.md')
            self._write_file(path)
            self.current_file = path
            self.setWindowTitle(f"{APP_TITLE} — {path.name}")
    
    def _write_file(self, path: Path):
        """Schreibt den Editor-Inhalt in eine Datei."""
        try:
            content = self.editor.toPlainText()
            path.write_text(content, encoding='utf-8')
            self._last_saved_content = content  # Für Änderungs-Tracking
        except Exception as e:
            self._show_error("Fehler", f"Datei konnte nicht gespeichert werden:\n{e}")
    
    def _export_pdf(self):
        """Exportiert das Dokument als PDF."""
        # Standard-Dateiname
        default_name = "document.pdf"
        if self.current_file:
            default_name = self.current_file.with_suffix('.pdf').name
        
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "PDF exportieren",
            str(Path.home() / default_name),
            "PDF (*.pdf)"
        )
        
        if file_path:
            path = Path(file_path)
            if not path.suffix:
                path = path.with_suffix('.pdf')
            
            try:
                # Config - kein Branding, kein Datum
                config = PDFConfig(
                    show_branding=False,
                    show_date=False,
                )
                
                # Schriftart und Größe aus UI-Einstellungen
                font_name = self.font_combo.currentText()
                font_size = self.size_slider.value()
                
                # Extra CSS für Benutzer-Einstellungen
                extra_css = f"""
                    body {{
                        font-family: "{font_name}", "Georgia", serif;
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
                
                # PDF generieren mit dem bewährten Konverter
                md_content = self.editor.toPlainText()
                pdf_bytes = markdown_to_pdf(md_content, config=config, extra_css=extra_css)
                
                # Schreiben
                path.write_bytes(pdf_bytes)
                
                # Erfolg in Titelleiste anzeigen
                self.setWindowTitle(f"{APP_TITLE} — ✓ PDF exportiert!")
                
                # Nach 3 Sekunden Titel zurücksetzen
                QTimer.singleShot(3000, lambda: self.setWindowTitle(
                    f"{APP_TITLE} — {self.current_file.name}" if self.current_file else APP_TITLE
                ))
                
                # PDF direkt öffnen (macOS)
                os.system(f'open "{path}"')
                
            except ImportError as e:
                self._show_error(
                    "WeasyPrint nicht installiert",
                    "Für den PDF-Export wird WeasyPrint benötigt.\n\n"
                    "Installation:\n"
                    "  pip install weasyprint\n"
                    "  brew install pango cairo gdk-pixbuf libffi"
                )
            except Exception as e:
                self._show_error("Export-Fehler", f"PDF konnte nicht erstellt werden:\n{e}")
    
    def _clear_document(self):
        """Setzt das Dokument zurück."""
        # Prüfe auf ungespeicherte Änderungen
        if not self._check_unsaved_changes():
            return
        
        self.editor.setPlainText(DEFAULT_MARKDOWN)
        self._last_saved_content = DEFAULT_MARKDOWN
        self.current_file = None
        self.setWindowTitle(APP_TITLE)
    
    # === Drag & Drop ===
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        """Handler für Drag-Enter Events."""
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls and urls[0].toLocalFile().endswith(('.md', '.markdown', '.txt')):
                event.acceptProposedAction()
    
    def dropEvent(self, event: QDropEvent):
        """Handler für Drop Events."""
        # Prüfe auf ungespeicherte Änderungen
        if not self._check_unsaved_changes():
            return
        
        urls = event.mimeData().urls()
        if urls:
            file_path = Path(urls[0].toLocalFile())
            self._load_file(file_path)


# =============================================================================
# Entry Point
# =============================================================================

def main():
    """Startet die Anwendung."""
    app = QApplication(sys.argv)
    
    # App-Metadaten
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("md2PDF")
    
    # macOS spezifisch
    if sys.platform == 'darwin':
        app.setStyle('Fusion')  # Konsistentes Styling
    
    window = Md2PdfApp()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
