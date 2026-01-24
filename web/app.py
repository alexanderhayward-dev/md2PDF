"""
md2PDF Web - Flask Backend
==========================
API für Markdown zu PDF Konvertierung.
"""

import os
from flask import Flask, render_template, request, send_file, jsonify
from io import BytesIO
import markdown

from converter import markdown_to_pdf, PDFConfig

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB max

@app.route('/')
def index():
    """Hauptseite mit Editor."""
    return render_template('index.html')


@app.route('/preview', methods=['POST'])
def preview():
    """Generiert HTML-Vorschau aus Markdown."""
    data = request.get_json()
    md_content = data.get('markdown', '')
    
    md_converter = markdown.Markdown(
        extensions=['tables', 'fenced_code', 'toc', 'smarty', 'md_in_html']
    )
    html = md_converter.convert(md_content)
    
    return jsonify({'html': html})


@app.route('/export', methods=['POST'])
def export_pdf():
    """Generiert PDF aus Markdown."""
    data = request.get_json()
    md_content = data.get('markdown', '')
    font_family = data.get('font', 'Georgia')
    font_size = data.get('size', 11)
    filename = data.get('filename', 'document')
    
    # Sanitize filename
    filename = "".join(c for c in filename if c.isalnum() or c in ('-', '_', ' ')).strip()
    if not filename:
        filename = 'document'
    
    config = PDFConfig(
        show_date=False,
        show_branding=False,
    )
    
    extra_css = f"""
        body {{
            font-family: "{font_family}", "Georgia", serif;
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
    
    try:
        pdf_bytes = markdown_to_pdf(md_content, config=config, extra_css=extra_css)
        
        buffer = BytesIO(pdf_bytes)
        buffer.seek(0)
        
        return send_file(
            buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'{filename}.pdf'
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/health')
def health():
    """Health check für Railway."""
    return jsonify({'status': 'ok', 'service': 'md2PDF Web'})


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5050))
    app.run(host='0.0.0.0', port=port, debug=os.environ.get('DEBUG', 'false').lower() == 'true')
