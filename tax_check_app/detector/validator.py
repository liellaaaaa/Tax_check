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
    date_patterns = [
        (r'\d{4}[\s年.\-/]\d{1,2}[\s月.\-/]\d{1,2}[\s日]?', '日期'),
        (r'(?:出口日期|申报日期|放行日期|Date of [Ee]xport)[^\n]{0,30}', '日期标签'),
    ]
    found_matches = []
    for pat, label in date_patterns:
        matches = re.findall(pat, text)
        found_matches.extend(matches)

    if found_matches:
        return [{
            'check': '出口日期检查',
            'passed': True,
            'detail': f'已检测到日期信息：{found_matches[0].strip()}',
            'severity': 'pass',
            'matches': found_matches[:5],
        }]
    return [{
        'check': '出口日期检查',
        'passed': False,
        'detail': '未检测到出口日期，请人工确认',
        'severity': 'warning',
        'matches': [],
    }]


def check_tax_rate(text: str, filename: str) -> list[dict]:
    """国内运输发票：税率为9%或1%"""
    rate_pattern = r'(\d+\.?\d*)\s*%'
    all_rates = re.findall(rate_pattern, text)

    if not all_rates:
        return [{
            'check': '税率检查',
            'passed': False,
            'detail': '未检测到税率信息，请人工确认',
            'severity': 'warning',
            'matches': [],
        }]

    valid_rates = {'9', '1', '9.0', '1.0'}
    found_valid = [r for r in all_rates if r in valid_rates]
    found_invalid = [r for r in all_rates if r not in valid_rates]

    results = []
    if found_valid:
        match_strs = [f'{r}%' for r in found_valid]
        results.append({
            'check': '税率检查',
            'passed': True,
            'detail': f'检测到合规税率：{"、".join(match_strs)}',
            'severity': 'pass',
            'matches': match_strs,
        })
    if found_invalid:
        match_strs = [f'{r}%' for r in found_invalid]
        results.append({
            'check': '税率检查',
            'passed': False,
            'detail': f'检测到非标准税率：{"、".join(match_strs)}，预期为9%或1%',
            'severity': 'warning',
            'matches': match_strs,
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
    '国内运输发票': [check_tax_rate],
    '合同': [check_trade_term, check_stamp_or_signature],
    '发票': [check_trade_term],
    'PI': [check_stamp_or_signature],
    '提单/运单': [check_stamp_or_signature],
    '代理报关委托书': [check_stamp_or_signature],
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
