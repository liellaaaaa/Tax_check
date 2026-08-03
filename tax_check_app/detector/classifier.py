"""
内容分类 + 成交方式自动检测 — 从 app.js 翻译
"""
import re
from pathlib import Path
from .rules import CONTENT_TYPE_KEYWORDS, PRICE_TERM_MAP, PRICE_TERM_DESC
from .matcher import needs_rename, match_filename
from .content_reader import read_file_as_text, IMAGE_EXTENSIONS


def _keyword_in_text(kw: str, text_lower: str, text_nospace: str) -> bool:
    """检查关键词是否出现在文本中。
    短英文关键词（≤4字符）用词边界匹配，避免 'PI' 命中 'Shipping'。
    同时检查去空格文本，应对 OCR 丢失空格（如 'PROFORMAINVOICE'）。
    """
    kw_lower = kw.lower()
    kw_nospace = re.sub(r'\s+', '', kw_lower)

    if len(kw_lower) <= 4 and kw_lower.isascii() and kw_lower.isalpha():
        if re.search(r'\b' + re.escape(kw_lower) + r'\b', text_lower):
            return True
        return re.search(r'\b' + re.escape(kw_nospace) + r'\b', text_nospace)

    if kw_lower in text_lower:
        return True
    return kw_nospace in text_nospace


# 内容分类时可识别的具体费用类型（电子发票按内容分流的目标）
FEE_SPECIFIC_TYPES = {'海运费', '空运费', '陆运费', '港杂费', '报关费', '保险费', '国内运输发票'}
# 统称类型：内容同时命中时优先级最低
GENERIC_TYPES = ('发票', '合同', '货代发票')


def classify_by_content(text: str) -> str | None:
    """从文件文字内容判断文档类型"""
    if not text:
        return None

    text_lower = text.lower()
    text_nospace = re.sub(r'\s+', '', text_lower)
    results = []

    for doc_type, keywords in CONTENT_TYPE_KEYWORDS.items():
        for kw in keywords:
            if _keyword_in_text(kw, text_lower, text_nospace):
                results.append({'type': doc_type, 'keyword': kw, 'confidence': len(kw)})
                break

    if not results:
        return None

    # 置信度相同时按类型优先级裁决，避免"未退税证明"误判为"出口退税联"
    TYPE_TIEBREAK = {'未退税证明': 1, '出口退税联': 2}
    results.sort(key=lambda x: (-x['confidence'], TYPE_TIEBREAK.get(x['type'], 9)))

    # 具体费用类型优先：电子发票内容含"海运费/港杂费"时，不被"货代发票"统称抢走
    fee = next((r for r in results if r['type'] in FEE_SPECIFIC_TYPES), None)
    if fee:
        return fee['type']

    # 排除统称类型后取置信度最高者
    specific = [r for r in results if r['type'] not in GENERIC_TYPES]
    if specific:
        return specific[0]['type']

    # 仅命中统称时：货代发票（服务费发票）> 发票/合同
    if any(r['type'] == '货代发票' for r in results):
        return '货代发票'

    return results[0]['type']


def detect_price_term_from_content(file_path: str) -> str | None:
    """从单个文件内容中检测成交方式"""
    ext = Path(file_path).suffix.lower()
    if ext not in ('.pdf', '.xlsx', '.xls', '.docx', '.doc'):
        return None

    text = read_file_as_text(file_path)
    if not text:
        return None

    upper = text.upper()

    if re.search(r'\bCIF\b', upper) or re.search(r'COST[\s,]*INSURANCE[\s,]*AND[\s,]*FREIGHT', text, re.I) or '成本加保险费加运费' in text:
        return 'CIF'

    if re.search(r'\bC&F\b|\bCNF\b|\bCFR\b', upper) or re.search(r'COST[\s,]*AND[\s,]*FREIGHT', text, re.I) or '成本加运费' in text:
        return 'C&F'

    if re.search(r'\bFOB\b', upper) or re.search(r'FREE[\s,]*ON[\s,]*BOARD', text, re.I) or '船上交货' in text:
        return 'FOB'

    if re.search(r'\bEXW\b', upper) or re.search(r'EX[\s,]*WORKS', text, re.I) or '工厂交货' in text:
        return 'EXW'

    return None


def auto_detect_price_term(file_paths: list[str]) -> str | None:
    """
    自动检测成交方式。
    优先级：报关底单 > 合同 > PI/形式发票 > 发票 > 其他文件
    """
    from .matcher import match_filename

    priority_keywords = {
        1: ['报关底单', '报关单', 'customs declaration'],
        2: ['合同', 'contract', '协议', 'agreement'],
        3: ['pi', 'proforma', '形式发票'],
        4: ['发票', 'invoice'],
    }

    config_stub = {'priceTerm': 'CIF', 'transportTerm': '监管仓库', 'trailerHas': True}

    scored = []
    for fp in file_paths:
        name = Path(fp).name
        ext = Path(fp).suffix.lower()
        if ext not in ('.pdf', '.xlsx', '.xls', '.docx', '.doc'):
            continue

        name_lower = name.lower()
        priority = 99
        for prio, keywords in priority_keywords.items():
            if any(kw in name_lower for kw in keywords):
                priority = prio
                break

        matched = match_filename(name, config_stub)
        if '报关底单' in matched:
            priority = 1
        elif '合同' in matched:
            priority = 2
        elif 'PI' in matched or '形式发票' in matched:
            priority = 3
        elif '发票' in matched:
            priority = 4

        scored.append((priority, fp))

    scored.sort(key=lambda x: x[0])

    for _, fp in scored:
        try:
            term = detect_price_term_from_content(fp)
            if term:
                return term
        except Exception:
            continue

    return None


def auto_classify_and_rename(files: list[dict]) -> int:
    """
    自动根据文件内容（PDF 文字/OCR、图片 OCR）重命名无意义文件名的文件。
    files: [{'path': str, 'currentName': str}, ...]
    返回重命名数量。
    """
    renamed = 0
    existing_names = {f['currentName'] for f in files}

    for f in files:
        ext = Path(f['currentName']).suffix.lower()
        if ext != '.pdf' and ext not in IMAGE_EXTENSIONS:
            continue
        if not needs_rename(f['currentName']):
            continue

        try:
            text = read_file_as_text(f['path'])
            detected = classify_by_content(text)
            if detected:
                ext = Path(f['currentName']).suffix
                new_name = detected + ext
                final_name = new_name
                counter = 2
                while final_name in existing_names:
                    final_name = f'{detected}({counter}){ext}'
                    counter += 1

                f['currentName'] = final_name
                existing_names.add(final_name)
                renamed += 1
        except Exception:
            continue

    return renamed


def build_expected_docs(config: dict) -> dict:
    """根据配置计算应传单据清单（来源：Excel 规则）"""
    price_term = config.get('priceTerm', 'CIF')
    transport_term = config.get('transportTerm', '监管仓库')
    trailer_has = config.get('trailerHas', True)

    base = [
        '报关底单', '送货单', '代理报关委托书', '委托报关协议', 'PI',
        '合同', '发票', '提单/运单', '出口发票', '出口退税联', '无纸化放行通知书',
        '入仓通知书/订舱确认书', '装箱单', '货代费用确认件', '货代水单', '出货图片',
        '未退税证明',
    ]
    optional = ['码头收据', '收汇水单']
    fees = PRICE_TERM_MAP.get(price_term, [])
    trailer = ['国内运输物流单', '国内运输水单'] if trailer_has else []
    transport = ['保税核注清单'] if transport_term == '监管仓库' else []

    return {'base': base, 'optional': optional, 'fees': fees, 'trailer': trailer, 'transport': transport}


def ocr_classify_unrecognized(files: list[dict]) -> int:
    """
    对文件名匹配失败的文件，尝试 OCR 内容分类并重命名。
    仅处理 status='unrecognized' 的文件，已匹配的不覆盖。
    结果缓存到 f['ocrTypes']，后续 run_detection 自动使用。
    返回新识别的文件数。
    """
    classified = 0
    existing_names = {f['currentName'] for f in files}

    for f in files:
        if f.get('status') == 'removed':
            continue
        if f.get('status') != 'unrecognized':
            continue
        if f.get('ocrTypes') is not None:
            continue
        ext = Path(f['currentName']).suffix.lower()
        if ext != '.pdf' and ext not in IMAGE_EXTENSIONS:
            f['ocrTypes'] = []
            continue
        try:
            text = read_file_as_text(f['path'])
            detected = classify_by_content(text)
            f['ocrTypes'] = [detected] if detected else []
            if detected:
                classified += 1
                suffix = Path(f['currentName']).suffix
                new_name = detected + suffix
                final_name = new_name
                counter = 2
                while final_name in existing_names:
                    final_name = f'{detected}({counter}){suffix}'
                    counter += 1
                f['currentName'] = final_name
                existing_names.add(final_name)
        except Exception:
            f['ocrTypes'] = []
    return classified


def _dispatch_invoice_by_content(f: dict) -> list[str]:
    """对仅命中 fallback '发票' 的文件按内容分流到费用类型。
    场景：名为"发票.pdf"的电子发票，内容实为海运费/港杂费/报关费/货代服务费发票。
    内容无法判断时保守保留 '发票'。
    """
    try:
        text = read_file_as_text(f['path'])
    except Exception:
        text = ''
    if not text:
        return ['发票']
    detected = classify_by_content(text)
    if detected in FEE_SPECIFIC_TYPES or detected == '货代发票':
        return [detected]
    return ['发票']


def run_detection(files: list[dict], config: dict) -> dict:
    """
    执行完整检测流程。
    优先级：文件名匹配 > 手动分类 > OCR 内容识别。
    files: [{'id': int, 'originalName': str, 'currentName': str, 'path': str, 'matchedTypes': list, 'status': str}, ...]
    返回检测结果摘要。
    """
    matched_type_set = set()

    for f in files:
        if f.get('status') == 'removed':
            continue
        types = match_filename(f['currentName'], config)
        if types == ['发票']:
            # 仅文件名 fallback 命中时按内容分流（手动分类/OCR 结果不覆盖）
            types = _dispatch_invoice_by_content(f)
        if not types:
            types = f.get('manualTypes') or []
        if not types:
            types = f.get('ocrTypes') or []
        if types:
            f['matchedTypes'] = types
            f['status'] = 'matched'
            matched_type_set.update(types)
        else:
            f['matchedTypes'] = []
            f['status'] = 'unrecognized'

    expected = build_expected_docs(config)
    all_docs = expected['base'] + expected['fees'] + expected['trailer'] + expected['transport']
    optional_docs = expected.get('optional', [])
    missing = [d for d in all_docs if d not in matched_type_set]
    unrecognized = [f for f in files if f.get('status') == 'unrecognized']

    return {
        'matchedTypeSet': list(matched_type_set),
        'expected': expected,
        'allDocs': all_docs,
        'optionalDocs': optional_docs,
        'missingDocs': missing,
        'unrecognizedFiles': unrecognized,
        'priceTermDesc': PRICE_TERM_DESC.get(config.get('priceTerm', 'CIF'), ''),
    }
