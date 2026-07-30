"""
内容分类 + 成交方式自动检测 — 从 app.js 翻译
"""
import re
from pathlib import Path
from .rules import CONTENT_TYPE_KEYWORDS, PRICE_TERM_MAP, PRICE_TERM_DESC
from .matcher import needs_rename, match_filename
from .content_reader import read_file_as_text


def classify_by_content(text: str) -> str | None:
    """从文件文字内容判断文档类型"""
    if not text:
        return None

    text_lower = text.lower()
    results = []

    for doc_type, keywords in CONTENT_TYPE_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in text_lower:
                results.append({'type': doc_type, 'keyword': kw, 'confidence': len(kw)})
                break

    if not results:
        return None

    results.sort(key=lambda x: x['confidence'], reverse=True)

    if len(results) == 1:
        return results[0]['type']

    specific = [r for r in results if r['type'] not in ('发票', '合同')]
    if specific:
        return specific[0]['type']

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
    自动根据 PDF 内容重命名无意义文件名的文件。
    files: [{'path': str, 'currentName': str}, ...]
    返回重命名数量。
    """
    renamed = 0
    existing_names = {f['currentName'] for f in files}

    for f in files:
        if not f['currentName'].lower().endswith('.pdf'):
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
        '合同', '提单/运单', '出口发票', '出口退税联', '无纸化放行通知书',
        '入仓通知书/订舱确认书', '装箱单', '货代费用确认件', '货代水单', '出货图片',
        '未退税证明',
    ]
    optional = ['码头收据', '收汇水单']
    fees = PRICE_TERM_MAP.get(price_term, [])
    trailer = ['国内运输物流单', '国内运输水单'] if trailer_has else []
    transport = ['保税核注清单'] if transport_term == '监管仓库' else []

    return {'base': base, 'optional': optional, 'fees': fees, 'trailer': trailer, 'transport': transport}


def run_detection(files: list[dict], config: dict) -> dict:
    """
    执行完整检测流程。
    files: [{'id': int, 'originalName': str, 'currentName': str, 'path': str, 'matchedTypes': list, 'status': str}, ...]
    返回检测结果摘要。
    """
    matched_type_set = set()

    for f in files:
        if f.get('status') == 'removed':
            continue
        types = match_filename(f['currentName'], config)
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
