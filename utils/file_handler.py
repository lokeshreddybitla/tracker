"""
file_handler.py — utilities for reading bills from various file formats.
Supported: images (jpg/png/webp/gif/bmp), PDF, DOCX, TXT, CSV, ZIP.
"""
import io
import zipfile
from pathlib import Path


IMAGE_EXTS  = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff'}
PDF_EXTS    = {'.pdf'}
DOCX_EXTS   = {'.docx', '.doc'}
TEXT_EXTS   = {'.txt', '.csv'}
ZIP_EXTS    = {'.zip'}


def get_file_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext in IMAGE_EXTS:  return 'image'
    if ext in PDF_EXTS:    return 'pdf'
    if ext in DOCX_EXTS:   return 'docx'
    if ext in TEXT_EXTS:   return 'text'
    if ext in ZIP_EXTS:    return 'zip'
    return 'unknown'


def extract_text_from_pdf(file_bytes: bytes) -> str:
    try:
        import pypdf
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)
    except Exception as e:
        return f"[PDF read error: {e}]"


def extract_text_from_docx(file_bytes: bytes) -> str:
    try:
        from docx import Document
        doc = Document(io.BytesIO(file_bytes))
        lines = []
        for para in doc.paragraphs:
            if para.text.strip():
                lines.append(para.text)
        # Also extract tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells)
                if row_text.strip("| "):
                    lines.append(row_text)
        return "\n".join(lines)
    except Exception as e:
        return f"[DOCX read error: {e}]"


def extract_text_from_txt(file_bytes: bytes) -> str:
    try:
        return file_bytes.decode('utf-8', errors='replace')
    except Exception as e:
        return f"[Text read error: {e}]"


def process_zip(zip_bytes: bytes) -> list:
    """
    Returns list of dicts:
      {'name': str, 'type': str, 'data': bytes}
    """
    results = []
    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
            for info in z.infolist():
                name = info.filename
                if name.endswith('/') or name.startswith('__MACOSX'):
                    continue
                ftype = get_file_type(name)
                if ftype == 'unknown':
                    continue
                with z.open(info) as f:
                    results.append({
                        'name': name,
                        'type': ftype,
                        'data': f.read()
                    })
    except Exception as e:
        results.append({'error': str(e)})
    return results


def prepare_for_gemini(file_bytes: bytes, filename: str) -> dict:
    """
    Returns {'mode': 'image'|'text', 'data': bytes|str, 'error': str|None}
    """
    ftype = get_file_type(filename)
    if ftype == 'image':
        return {'mode': 'image', 'data': file_bytes, 'error': None}
    elif ftype == 'pdf':
        text = extract_text_from_pdf(file_bytes)
        return {'mode': 'text', 'data': text, 'error': None}
    elif ftype == 'docx':
        text = extract_text_from_docx(file_bytes)
        return {'mode': 'text', 'data': text, 'error': None}
    elif ftype == 'text':
        text = extract_text_from_txt(file_bytes)
        return {'mode': 'text', 'data': text, 'error': None}
    else:
        return {'mode': None, 'data': None, 'error': f"Unsupported file type: {filename}"}
