"""
文件内容读取器 — 替代浏览器端的 pdf.js / XLSX.js
支持：文字型 PDF 直接提取 / 扫描型 PDF 渲染后 OCR / 图片 OCR
"""
import os
import logging
import warnings
from pathlib import Path

_pypdf_logger = logging.getLogger('pypdf')
_pypdf_logger.setLevel(logging.CRITICAL)
_pypdf_logger.addFilter(lambda record: False)
logging.getLogger('pypdf._cmap').setLevel(logging.CRITICAL)
logging.getLogger('pypdf.generic').setLevel(logging.CRITICAL)
warnings.filterwarnings('ignore', module='pypdf')

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.webp', '.tiff', '.tif'}

_ocr_engine = None


def _get_ocr():
    """延迟初始化 RapidOCR 引擎（首次调用时加载模型）"""
    global _ocr_engine
    if _ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr_engine = RapidOCR()
    return _ocr_engine


def ocr_image(image_path: str) -> str:
    """对图片文件执行 OCR，返回识别文本"""
    try:
        ocr = _get_ocr()
        result, _ = ocr(image_path)
        if not result:
            return ''
        return '\n'.join(line[1] for line in result)
    except Exception:
        return ''


def ocr_image_bytes(image_bytes: bytes) -> str:
    """对图片二进制数据执行 OCR"""
    try:
        import numpy as np
        from PIL import Image
        import io
        img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
        img_array = np.array(img)
        ocr = _get_ocr()
        result, _ = ocr(img_array)
        if not result:
            return ''
        return '\n'.join(line[1] for line in result)
    except Exception:
        return ''


def _is_scanned_pdf(file_path: str, text: str) -> bool:
    """判断 PDF 是否为扫描件（文字层内容极少但包含图片）"""
    if len(text.strip()) > 50:
        return False
    try:
        import fitz
        doc = fitz.open(file_path)
        has_images = any(page.get_images() for page in doc)
        doc.close()
        return has_images
    except Exception:
        return False


def _ocr_pdf_pages(file_path: str, max_pages: int = 5) -> str:
    """将 PDF 页面渲染为图片后 OCR（用于扫描件）"""
    try:
        import fitz
        doc = fitz.open(file_path)
        texts = []
        for i, page in enumerate(doc):
            if i >= max_pages:
                break
            pix = page.get_pixmap(dpi=200)
            img_bytes = pix.tobytes('png')
            page_text = ocr_image_bytes(img_bytes)
            if page_text:
                texts.append(page_text)
        doc.close()
        return '\n'.join(texts)
    except Exception:
        return ''


def read_pdf_as_text(file_path: str) -> str:
    """提取 PDF 文字内容；若为扫描件则自动 OCR"""
    text = ''

    try:
        import pdfplumber
        texts = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    texts.append(t)
        text = '\n'.join(texts)
    except Exception:
        pass

    if not text:
        try:
            from pypdf import PdfReader
            reader = PdfReader(file_path)
            texts = []
            for page in reader.pages:
                t = page.extract_text()
                if t:
                    texts.append(t)
            text = '\n'.join(texts)
        except Exception:
            pass

    if _is_scanned_pdf(file_path, text):
        ocr_text = _ocr_pdf_pages(file_path)
        if ocr_text:
            text = ocr_text

    return text


def read_excel_as_text(file_path: str) -> str:
    """用 openpyxl 提取 .xlsx 文字内容"""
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


def read_xls_as_text(file_path: str) -> str:
    """用 xlrd 提取 .xls 文字内容"""
    try:
        import xlrd
        wb = xlrd.open_workbook(file_path)
        texts = []
        for ws in wb.sheets():
            for rx in range(ws.nrows):
                cells = [str(ws.cell_value(rx, cx)) for cx in range(ws.ncols)]
                texts.append(' '.join(cells))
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
    """根据扩展名自动选择读取方式（含 OCR 支持）"""
    ext = Path(file_path).suffix.lower()
    if ext == '.pdf':
        return read_pdf_as_text(file_path)
    elif ext in IMAGE_EXTENSIONS:
        return ocr_image(file_path)
    elif ext == '.xlsx':
        return read_excel_as_text(file_path)
    elif ext == '.xls':
        return read_xls_as_text(file_path)
    elif ext in ('.docx', '.doc'):
        return read_docx_as_text(file_path)
    return ''
