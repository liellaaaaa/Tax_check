"""
PDF 高亮标注器 — 用 PyMuPDF 在 PDF 中对检测到的文字添加高亮标注
"""
import os
import fitz  # PyMuPDF


# 不同校验结果对应的高亮颜色
COLORS = {
    'pass': (0.2, 0.8, 0.4),      # 绿色 — 通过
    'warning': (1.0, 0.7, 0.0),   # 橙色 — 需确认
    'fail': (1.0, 0.3, 0.3),      # 红色 — 未通过
}


def highlight_pdf(pdf_path: str, snippets: list[str], output_path: str = None) -> str | None:
    """
    在 PDF 中搜索并高亮指定的文字片段。
    返回标注后的 PDF 路径，失败返回 None。
    """
    if not snippets:
        return None

    if output_path is None:
        base, ext = os.path.splitext(pdf_path)
        output_path = f'{base}_highlighted{ext}'

    try:
        doc = fitz.open(pdf_path)
    except Exception:
        return None

    highlighted_count = 0

    for page in doc:
        for snippet in snippets:
            snippet = snippet.strip()
            if not snippet or len(snippet) < 2:
                continue

            text_instances = page.search_for(snippet)
            for inst in text_instances:
                highlight = page.add_highlight_annot(inst)
                highlight.set_colors(stroke=COLORS['pass'])
                highlight.set_opacity(0.35)
                highlight.update()
                highlighted_count += 1

    if highlighted_count == 0:
        doc.close()
        return None

    try:
        doc.save(output_path)
        doc.close()
        return output_path
    except Exception:
        doc.close()
        return None


def highlight_pdf_with_checks(pdf_path: str, checks: list[dict], output_path: str = None) -> str | None:
    """
    根据校验结果列表，用不同颜色高亮对应的文字。
    checks: [{'matches': [...], 'severity': 'pass'/'warning'/'fail'}, ...]
    """
    if not checks:
        return None

    if output_path is None:
        base, ext = os.path.splitext(pdf_path)
        output_path = f'{base}_highlighted{ext}'

    try:
        doc = fitz.open(pdf_path)
    except Exception:
        return None

    highlighted_count = 0

    for page in doc:
        for check in checks:
            matches = check.get('matches', [])
            severity = check.get('severity', 'pass')
            color = COLORS.get(severity, COLORS['pass'])

            for snippet in matches:
                snippet = snippet.strip()
                if not snippet or len(snippet) < 2:
                    continue

                text_instances = page.search_for(snippet)
                for inst in text_instances:
                    highlight = page.add_highlight_annot(inst)
                    highlight.set_colors(stroke=color)
                    highlight.set_opacity(0.35)
                    highlight.update()
                    highlighted_count += 1

    if highlighted_count == 0:
        doc.close()
        return None

    try:
        doc.save(output_path)
        doc.close()
        return output_path
    except Exception:
        doc.close()
        return None
