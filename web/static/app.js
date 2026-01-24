/**
 * md2PDF Web - Frontend Application
 */

// DOM Elements
const editor = document.getElementById('editor');
const preview = document.getElementById('preview');
const charCount = document.getElementById('charCount');
const fontSelect = document.getElementById('fontSelect');
const sizeSlider = document.getElementById('sizeSlider');
const sizeValue = document.getElementById('sizeValue');
const filenameInput = document.getElementById('filename');
const exportBtn = document.getElementById('exportPdf');
const newDocBtn = document.getElementById('newDoc');
const openFileBtn = document.getElementById('openFile');
const fileInput = document.getElementById('fileInput');
const saveFileBtn = document.getElementById('saveFile');
const toast = document.getElementById('toast');
const loading = document.getElementById('loading');

// Debounce helper
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Toast notification
function showToast(message, type = 'success') {
    toast.textContent = message;
    toast.className = `toast ${type} show`;
    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// Loading overlay
function setLoading(show) {
    if (show) {
        loading.classList.add('show');
    } else {
        loading.classList.remove('show');
    }
}

// Update preview
async function updatePreview() {
    const markdown = editor.value;
    
    // Update char count
    charCount.textContent = `${markdown.length} Zeichen`;
    
    if (!markdown.trim()) {
        preview.innerHTML = '<p style="color: #999; font-style: italic;">Beginne zu schreiben, um die Vorschau zu sehen...</p>';
        return;
    }
    
    try {
        const response = await fetch('/preview', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ markdown }),
        });
        
        const data = await response.json();
        preview.innerHTML = data.html;
    } catch (error) {
        console.error('Preview error:', error);
    }
}

// Export PDF
async function exportPdf() {
    const markdown = editor.value;
    
    if (!markdown.trim()) {
        showToast('Bitte gib zuerst Text ein', 'error');
        return;
    }
    
    setLoading(true);
    
    try {
        const response = await fetch('/export', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                markdown,
                font: fontSelect.value,
                size: parseInt(sizeSlider.value),
                filename: filenameInput.value || 'document',
            }),
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || 'PDF-Export fehlgeschlagen');
        }
        
        // Download the PDF
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${filenameInput.value || 'document'}.pdf`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
        
        showToast('PDF erfolgreich exportiert! ✓', 'success');
    } catch (error) {
        console.error('Export error:', error);
        showToast(`Fehler: ${error.message}`, 'error');
    } finally {
        setLoading(false);
    }
}

// New document
function newDocument() {
    if (editor.value.trim() && !confirm('Aktuelles Dokument verwerfen?')) {
        return;
    }
    editor.value = '';
    filenameInput.value = 'document';
    updatePreview();
    showToast('Neues Dokument erstellt', 'success');
}

// Open file
function openFile(e) {
    const file = e.target.files[0];
    if (!file) return;
    
    const reader = new FileReader();
    reader.onload = (event) => {
        editor.value = event.target.result;
        
        // Set filename from file
        const name = file.name.replace(/\.(md|txt|markdown)$/i, '');
        filenameInput.value = name;
        
        updatePreview();
        showToast(`"${file.name}" geladen`, 'success');
    };
    reader.readAsText(file);
    
    // Reset input so same file can be loaded again
    e.target.value = '';
}

// Save as .md file
function saveFile() {
    const markdown = editor.value;
    const filename = filenameInput.value || 'document';
    
    const blob = new Blob([markdown], { type: 'text/markdown' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${filename}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);
    
    showToast('Markdown-Datei gespeichert', 'success');
}

// Update size display
function updateSizeDisplay() {
    sizeValue.textContent = `${sizeSlider.value}pt`;
}

// Event listeners
editor.addEventListener('input', debounce(updatePreview, 300));
sizeSlider.addEventListener('input', updateSizeDisplay);
exportBtn.addEventListener('click', exportPdf);
newDocBtn.addEventListener('click', newDocument);
openFileBtn.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', openFile);
saveFileBtn.addEventListener('click', saveFile);

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
    // Cmd/Ctrl + S = Save
    if ((e.metaKey || e.ctrlKey) && e.key === 's') {
        e.preventDefault();
        saveFile();
    }
    // Cmd/Ctrl + E = Export PDF
    if ((e.metaKey || e.ctrlKey) && e.key === 'e') {
        e.preventDefault();
        exportPdf();
    }
    // Cmd/Ctrl + N = New document
    if ((e.metaKey || e.ctrlKey) && e.key === 'n') {
        e.preventDefault();
        newDocument();
    }
});

// Drag & drop support
editor.addEventListener('dragover', (e) => {
    e.preventDefault();
    editor.style.borderColor = 'var(--accent-blue)';
});

editor.addEventListener('dragleave', () => {
    editor.style.borderColor = '';
});

editor.addEventListener('drop', (e) => {
    e.preventDefault();
    editor.style.borderColor = '';
    
    const file = e.dataTransfer.files[0];
    if (file && /\.(md|txt|markdown)$/i.test(file.name)) {
        const reader = new FileReader();
        reader.onload = (event) => {
            editor.value = event.target.result;
            const name = file.name.replace(/\.(md|txt|markdown)$/i, '');
            filenameInput.value = name;
            updatePreview();
            showToast(`"${file.name}" geladen`, 'success');
        };
        reader.readAsText(file);
    }
});

// Initialize
updatePreview();
updateSizeDisplay();

// Set initial example content
if (!editor.value) {
    editor.value = `# Willkommen bei md2PDF

Dies ist ein **Markdown zu PDF** Konverter mit Live-Vorschau.

## Features

- ✨ Live-Vorschau während der Eingabe
- 📄 Hochwertiger PDF-Export
- 🎨 Anpassbare Schriftart und Größe
- 📁 Markdown-Dateien öffnen und speichern

## Beispiel-Tabelle

| Feature | Beschreibung |
|---------|--------------|
| Editor | Syntax-Highlighting |
| Vorschau | Echtzeit-Rendering |
| Export | Professionelle PDFs |

## Code-Beispiel

\`\`\`python
def hello():
    print("Hello, md2PDF!")
\`\`\`

> **Tipp:** Verwende \`Cmd+E\` für schnellen PDF-Export!

---

*Erstellt mit md2PDF – powered by hayONE*`;
    updatePreview();
}
