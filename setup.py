"""
py2app Build-Konfiguration für md2PDF
=====================================

Erstellt eine standalone macOS .app:

    python setup.py py2app

Das Bundle wird in dist/md2PDF.app erstellt.

Voraussetzungen:
    pip install py2app
    pip install -r requirements.txt
    brew install pango cairo gdk-pixbuf libffi
"""

from setuptools import setup

APP = ['app.py']
APP_NAME = 'md2PDF'

DATA_FILES = [
    ('', ['pdf_style.css']),  # CSS Template mitnehmen
]

OPTIONS = {
    'argv_emulation': False,
    # 'iconfile': 'icon.icns',  # Optional: eigenes Icon hinzufügen
    'plist': {
        'CFBundleName': APP_NAME,
        'CFBundleDisplayName': APP_NAME,
        'CFBundleIdentifier': 'com.md2pdf.app',
        'CFBundleVersion': '1.0.0',
        'CFBundleShortVersionString': '1.0.0',
        'NSHighResolutionCapable': True,
        'LSMinimumSystemVersion': '11.0',
        'CFBundleDocumentTypes': [
            {
                'CFBundleTypeName': 'Markdown Document',
                'CFBundleTypeRole': 'Editor',
                'LSHandlerRank': 'Alternate',
                'CFBundleTypeExtensions': ['md', 'markdown'],
                'CFBundleTypeMIMETypes': ['text/markdown'],
            }
        ],
        'NSRequiresAquaSystemAppearance': False,  # Dark Mode Support
    },
    'packages': [
        'PySide6',
        'markdown',
        'weasyprint',
    ],
    'includes': [
        'PySide6.QtWebEngineWidgets',
        'PySide6.QtWebEngineCore',
    ],
    'excludes': [
        'tkinter',
        'unittest',
        'test',
    ],
    'frameworks': [
        # WeasyPrint Abhängigkeiten (Homebrew Pfade)
        '/opt/homebrew/lib/libpango-1.0.dylib',
        '/opt/homebrew/lib/libcairo.dylib',
        '/opt/homebrew/lib/libgdk_pixbuf-2.0.dylib',
    ],
}

setup(
    name=APP_NAME,
    app=APP,
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
)
