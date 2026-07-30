"""
文件内容读取器 — 替代浏览器端的 pdf.js / XLSX.js
"""
import os
from pathlib import Path


def read_pdf_as_text(file_path: str) -> str:
    """用 pypdf 提取 PDF 文字内容"""
    try:
        from pypdf import PdfReader
        reader = PdfReader(file_path)
        texts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                texts.append(text)
        return '\n'.join(texts)
    except Exception:
        pass

    try:
        import pdfplumber
        texts = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    texts.append(text)
        return '\n'.join(texts)
    except Exception:
        return ''


def read_excel_as_text(file_path: str) -> str:
    """用 openpyxl 提取 Excel 文字内容"""
    try:
        from openpyxl import load_workbook
        wb = load_workbook(file_path, read_only=True, data_only=True)
        texts = []
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            for row in ws.iter_rows(values_only=True):
                cells = [str(c) if c is not None else '' for c in row]
                texts.append(' '.join(cells))
        wb.close()
        return ' '.join(texts)
    except Exception:
        return ''


def read_docx_as_text(file_path: str) -> str:
    """用 python-docx 提取 Word 文字内容"""
    try:
        from docx import Document
        doc = Document(file_path)
        texts = [p.text for p in doc.paragraphs if p.text.strip()]
        return '\n'.join(texts)
    except Exception:
        return ''


def read_file_as_text(file_path: str) -> str:
    """根据扩展名自动选择读取方式"""
    ext = Path(file_path).suffix.lower()
    if ext == '.pdf':
        return read_pdf_as_text(file_path)
    elif ext in ('.xlsx', '.xls'):
        return read_excel_as_text(file_path)
    elif ext in ('.docx', '.doc'):
        return read_docx_as_text(file_path)
    return ''
