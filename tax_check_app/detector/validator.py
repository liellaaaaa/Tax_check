"""
PDF 内容校验器 — 根据 Excel "注意点" 列实现的自动化检查
来源：3-4 WA305 HT250221A02 USD10800 退税资料.xlsx

每条校验规则返回:
  {'check': str, 'passed': bool, 'detail': str, 'severity': str, 'matches': list[str]}
  severity: pass / warning / fail
  matches: 在 PDF 中找到的具体文字片段（用于高亮标注）
"""
import re
from .content_reader import read_file_as_text


def check_sensitive_words(text: str, filename: str) -> list[dict]:
    """送货单：不能出现清远、新厂、旧厂等敏感字眼"""
    sensitive = ['清远', '新厂', '旧厂']
    found = [w for w in sensitive if w in text]
    if found:
        return [{
            'check': '敏感字眼检查',
            'passed': False,
            'detail': f'发现敏感字眼：{"、".join(found)}',
            'severity': 'fail',
            'matches': found,
        }]
    return [{
        'check': '敏感字眼检查',
        'passed': True,
        'detail': '未发现敏感字眼',
        'severity': 'pass',
        'matches': [],
    }]


def check_export_date(text: str, filename: str) -> list[dict]:
    """报关底单：需要显示出口日期"""
    # 日期值：标准格式（2026-02-10 / 2026年02月10日）与独立 8 位连写（20260210）
    # 8 位日期需前后非数字，避免误匹配纳税人识别号/预录入编号等长数字串内的片段
    date_patterns = [
        (r'\d{4}[\s年.\-/]\d{1,2}[\s月.\-/]\d{1,2}[\s日]?', '日期'),
        (r'(?<![\d])(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])(?![\d])', '8位日期'),
    ]
    # 日期标签：单独捕获短串，避免贪婪吞并整行文本导致 PDF 高亮精确匹配失败
    label_pattern = r'(出口日期|申报日期|放行日期|Date of [Ee]xport)'
    found: list[str] = []
    for pat, label in date_patterns:
        found.extend(re.findall(pat, text))
    found.extend(re.findall(label_pattern, text))
    found = list(dict.fromkeys(m.strip() for m in found if m.strip()))

    if found:
        return [{
            'check': '出口日期检查',
            'passed': True,
            'detail': f'已检测到日期信息：{"、".join(found[:4])}',
            'severity': 'pass',
            'matches': found[:8],
        }]
    return [{
        'check': '出口日期检查',
        'passed': False,
        'detail': '未检测到出口日期，请人工确认',
        'severity': 'warning',
        'matches': [],
    }]


# ================================================================
# 发票类单据预期税率（按单据类型）
# exempt=True 表示允许免税发票（0% 或"免税"字样）
# ================================================================
INVOICE_TAX_RULES = {
    '海运费': {'rates': {'0%'}, 'exempt': True, 'desc': '免税（0%）'},
    '空运费': {'rates': {'0%'}, 'exempt': True, 'desc': '免税（0%）'},
    '陆运费': {'rates': {'0%'}, 'exempt': True, 'desc': '免税（0%）'},
    '港杂费': {'rates': {'6%', '3%', '1%'}, 'desc': '6%、3%或1%'},
    '报关费': {'rates': {'6%', '3%', '1%'}, 'desc': '6%、3%或1%'},
    '保险费': {'rates': {'6%', '3%', '1%'}, 'exempt': True, 'desc': '免税或6%、3%、1%'},
    '国内运输发票': {'rates': {'9%', '1%'}, 'desc': '9%或1%'},
    '货代发票': {'rates': {'6%', '3%', '1%'}, 'exempt': True, 'desc': '免税或6%、3%、1%'},
}

_EXEMPT_WORDS = ('免税', '免征')


def _normalize_rate(r: str) -> str:
    """'9.0%' → '9%'，'0.00%' → '0%'，保留其他小数"""
    r = r.replace(' ', '')
    num = r.rstrip('%')
    if '.' in num:
        int_part, dec_part = num.split('.', 1)
        if all(c == '0' for c in dec_part):
            num = int_part
    return num + '%'


def check_invoice_tax_rate(text: str, filename: str, doc_type: str) -> list[dict]:
    """货代发票类单据：识别"税率/征税率"标签及其值并核对预期税率，用于高亮标注"""
    rule = INVOICE_TAX_RULES.get(doc_type)
    if not rule:
        return []

    labels = re.findall(r'(税率|征税率)', text)
    rates = re.findall(r'(\d+(?:\.\d+)?\s*%)', text)
    exempt_found = any(kw in text for kw in _EXEMPT_WORDS)

    if not labels and not rates and not exempt_found:
        return [{
            'check': '税率检查',
            'passed': False,
            'detail': '未检测到税率/征税率信息，请人工确认',
            'severity': 'warning',
            'matches': [],
        }]

    def make(passed: bool, detail: str, severity: str, extra: list[str]) -> dict:
        return {
            'check': '税率检查',
            'passed': passed,
            'detail': detail,
            'severity': severity,
            'matches': list(dict.fromkeys(labels + rates + extra)),
        }

    results = []
    found_valid, found_invalid = [], []
    for r in rates:
        if _normalize_rate(r) in rule['rates']:
            found_valid.append(r)
        elif rule.get('exempt') and _normalize_rate(r) in {'0%'}:
            found_valid.append(r)
        else:
            found_invalid.append(r)

    if exempt_found:
        results.append(make(True, f'检测到免税发票，预期为{rule["desc"]}', 'pass', list(_EXEMPT_WORDS)))
    if found_valid:
        results.append(make(True, f'检测到合规税率：{"、".join(found_valid)}，预期为{rule["desc"]}', 'pass', []))
    if found_invalid:
        results.append(make(False, f'检测到非预期税率：{"、".join(found_invalid)}，预期为{rule["desc"]}', 'warning', []))
    if not results:
        results.append(make(False, '未检测到预期税率，请人工确认', 'warning', []))
    return results


def check_entrust_agreement(text: str, filename: str) -> list[dict]:
    """委托报关协议：核对委托/被委托方关键字段与双方盖章，并高亮对应文字"""
    field_keywords = [
        ('货物名称', ['货物名称', '商品名称', '主要货物']),
        ('HS编码', ['HS编码', 'HS 编码', '商品编码', 'HS Code', 'HS code']),
        ('被委托方', ['被委托方', '报关行']),
        ('报关单编号', ['报关单编号', '报关单号', '报关单号码']),
        ('双方盖章', ['双方盖章', '盖章', '签章', '印章', '公章', 'stamp', 'seal']),
    ]
    results = []
    for label, kws in field_keywords:
        found = [kw for kw in kws if kw in text]
        results.append({
            'check': f'{label}检查',
            'passed': bool(found),
            'detail': f'检测到：{"、".join(found)}' if found else f'未检测到{label}相关字段，请人工核对',
            'severity': 'pass' if found else 'warning',
            'matches': found,
        })
    return results


def check_trade_term(text: str, filename: str, expected_term: str = None) -> list[dict]:
    """合同/发票：交易方式描述应和报关底单一致"""
    term_map = {
        'CIF': [r'\bCIF\b', r'COST[\s,]*INSURANCE[\s,]*AND[\s,]*FREIGHT', r'成本加保险费加运费'],
        'FOB': [r'\bFOB\b', r'FREE[\s,]*ON[\s,]*BOARD', r'船上交货'],
        'C&F': [r'\bC&F\b', r'\bCNF\b', r'\bCFR\b', r'COST[\s,]*AND[\s,]*FREIGHT', r'成本加运费'],
        'EXW': [r'\bEXW\b', r'EX[\s,]*WORKS', r'工厂交货'],
    }

    terms_found = []
    matched_texts = []
    for term, patterns in term_map.items():
        for pat in patterns:
            m = re.search(pat, text, re.I)
            if m:
                terms_found.append(term)
                matched_texts.append(m.group())
                break

    if not terms_found:
        return [{
            'check': '成交方式检查',
            'passed': False,
            'detail': '未检测到成交方式描述',
            'severity': 'warning',
            'matches': [],
        }]

    results = []
    if expected_term:
        if expected_term in terms_found:
            results.append({
                'check': '成交方式检查',
                'passed': True,
                'detail': f'检测到成交方式：{"、".join(terms_found)}，与配置一致',
                'severity': 'pass',
                'matches': matched_texts,
            })
        else:
            results.append({
                'check': '成交方式检查',
                'passed': False,
                'detail': f'检测到成交方式：{"、".join(terms_found)}，但配置为 {expected_term}，请确认是否一致',
                'severity': 'warning',
                'matches': matched_texts,
            })
    else:
        results.append({
            'check': '成交方式检查',
            'passed': True,
            'detail': f'检测到成交方式：{"、".join(terms_found)}',
            'severity': 'pass',
            'matches': matched_texts,
        })
    return results


def check_stamp_or_signature(text: str, filename: str) -> list[dict]:
    """提单/运单/PI/合同：需要签名或盖章"""
    stamp_keywords = [
        '盖章', '签章', '签名', '印章', '公章', '财务章', '合同章',
        'stamp', 'signature', 'seal', 'signed', 'stamped',
    ]
    found = [kw for kw in stamp_keywords if kw.lower() in text.lower()]

    if found:
        return [{
            'check': '签章检查',
            'passed': True,
            'detail': f'检测到签章相关文字：{"、".join(found[:3])}',
            'severity': 'pass',
            'matches': found,
        }]
    return [{
        'check': '签章检查',
        'passed': False,
        'detail': '未检测到签章相关文字，请人工确认是否有签名或盖章',
        'severity': 'warning',
        'matches': [],
    }]


# ================================================================
# 文档类型 → 校验规则映射
# ================================================================
VALIDATION_RULES = {
    '送货单': [check_sensitive_words],
    '报关底单': [check_export_date],
    '国内运输发票': [check_invoice_tax_rate],
    '海运费': [check_invoice_tax_rate],
    '空运费': [check_invoice_tax_rate],
    '陆运费': [check_invoice_tax_rate],
    '港杂费': [check_invoice_tax_rate],
    '报关费': [check_invoice_tax_rate],
    '保险费': [check_invoice_tax_rate],
    '货代发票': [check_invoice_tax_rate],
    '合同': [check_trade_term, check_stamp_or_signature],
    '发票': [check_trade_term],
    'PI': [check_stamp_or_signature],
    '提单/运单': [check_stamp_or_signature],
    '代理报关委托书': [check_stamp_or_signature],
    '委托报关协议': [check_entrust_agreement],
}


def validate_file(doc_type: str, file_path: str, config: dict) -> list[dict]:
    """对单个文件执行所有适用的校验规则"""
    rules = VALIDATION_RULES.get(doc_type, [])
    if not rules:
        return []

    text = read_file_as_text(file_path)
    if not text:
        return [{
            'check': '内容读取',
            'passed': False,
            'detail': '无法提取文件文字内容（可能是扫描件/图片），需人工审核',
            'severity': 'warning',
            'matches': [],
        }]

    results = []
    for rule_fn in rules:
        if rule_fn == check_trade_term:
            result = rule_fn(text, file_path, expected_term=config.get('priceTerm'))
        elif rule_fn == check_invoice_tax_rate:
            result = rule_fn(text, file_path, doc_type)
        else:
            result = rule_fn(text, file_path)
        results.extend(result)

    return results


def validate_all_files(files: list[dict], config: dict) -> dict[int, list[dict]]:
    """对所有已匹配文件执行校验，返回 {file_id: [results]}"""
    validation_results = {}

    for f in files:
        if f.get('status') == 'removed':
            continue
        if not f.get('matchedTypes'):
            continue

        ext = f['currentName'].rsplit('.', 1)[-1].lower() if '.' in f['currentName'] else ''
        if ext not in ('pdf', 'docx', 'doc', 'xlsx', 'xls'):
            continue

        for doc_type in f['matchedTypes']:
            results = validate_file(doc_type, f['path'], config)
            if results:
                if f['id'] not in validation_results:
                    validation_results[f['id']] = []
                validation_results[f['id']].extend(results)

    return validation_results


def collect_highlights(validation_results: dict[int, list[dict]]) -> dict[int, list[str]]:
    """从校验结果中提取需要高亮的文字片段，返回 {file_id: [text_snippets]}"""
    highlights = {}
    for fid, checks in validation_results.items():
        snippets = []
        for check in checks:
            if check.get('matches'):
                snippets.extend(check['matches'])
        if snippets:
            highlights[fid] = snippets
    return highlights
