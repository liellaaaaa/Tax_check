"""
文件名匹配逻辑 — 从 app.js 翻译
"""
import re
from .rules import MATCH_RULES


def is_uuid_or_hash(filename: str) -> bool:
    """检查文件名是否为 UUID 或无意义哈希（含 hash_后缀 形式）"""
    name = re.sub(r'\.[^.]+$', '', filename)
    uuid_re = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.I)
    hash_re = re.compile(r'^[0-9a-f]{32,}([_\-]\w+)?$', re.I)
    return bool(uuid_re.match(name)) or bool(hash_re.match(name))


def normalize_filename(filename: str) -> str:
    """去除文件名中的噪声（UUID、批次号、日期等）"""
    name = re.sub(r'\.[^.]+$', '', filename)
    name = re.sub(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', '', name, flags=re.I)
    name = re.sub(r'WA\d+\s+HT\d+[A-Z]\d+\s+USD\s*[\d,]+', '', name, flags=re.I)
    name = re.sub(r'[A-Z]{2,}[A-Z0-9]{8,}', '', name)
    name = re.sub(r'\d{4}[.\-/]\d{1,2}[.\-/]\d{1,2}', '', name)
    name = re.sub(r'\b\d{6,}\b', '', name)
    name = re.sub(r'(?<=\b[A-Z])\s+(?=[A-Z]\b)', '', name)
    return name.strip()


def has_concatenated_types(normalized_name: str) -> bool:
    """检测文件名是否包含多个已知文档类型（拼接型）"""
    all_keywords = []
    for rule in MATCH_RULES:
        if rule.get('fallback'):
            continue
        kws = list(rule.get('keywords', [])) + list(rule.get('aliases', []))
        for kw in kws:
            all_keywords.append({'keyword': kw.lower(), 'type': rule['type']})

    all_keywords.sort(key=lambda x: len(x['keyword']), reverse=True)

    match_count = 0
    remaining = normalized_name.lower()
    matched_types = set()

    for item in all_keywords:
        if item['keyword'] in remaining and item['type'] not in matched_types:
            match_count += 1
            matched_types.add(item['type'])
            remaining = remaining.replace(item['keyword'], '', 1)
            if match_count >= 2:
                return True
    return False


def _is_rule_active(rule: dict, config: dict) -> bool:
    """判断规则在当前配置下是否生效"""
    price_term = rule.get('priceTerm')
    if price_term and config.get('priceTerm') not in price_term:
        return False
    transport_required = rule.get('transportRequired')
    if transport_required and config.get('transportTerm') != transport_required:
        return False
    if rule.get('trailerRequired') and not config.get('trailerHas'):
        return False
    return True


def _try_match(text: str, rule: dict) -> bool:
    """检查文本是否匹配某条规则的关键词"""
    all_keywords = list(rule.get('keywords', [])) + list(rule.get('aliases', []))
    text_lower = text.lower()
    return any(kw.lower() in text_lower for kw in all_keywords)


def match_filename(filename: str, config: dict) -> list[str]:
    """
    根据文件名和当前配置，返回匹配到的文档类型列表。
    支持一文多挂（顿号分隔）。
    """
    name_without_ext = re.sub(r'\.[^.]+$', '', filename)

    if is_uuid_or_hash(name_without_ext + '.pdf'):
        return []

    normalized = normalize_filename(filename)
    matched = []

    parts = [s.strip() for s in name_without_ext.split('、') if s.strip()]
    has_multi = len(parts) == 1 and has_concatenated_types(normalized)

    if has_multi:
        for rule in MATCH_RULES:
            if rule.get('fallback'):
                continue
            if not _is_rule_active(rule, config):
                continue
            if _try_match(normalized, rule):
                if rule['type'] not in matched:
                    matched.append(rule['type'])
    else:
        for seg in parts:
            seg_matched = False
            for rule in MATCH_RULES:
                if rule.get('fallback'):
                    continue
                if not _is_rule_active(rule, config):
                    continue
                if _try_match(seg, rule):
                    if rule['type'] not in matched:
                        matched.append(rule['type'])
                    seg_matched = True
                    break
            if not seg_matched:
                # 段未命中具体规则时，尝试 fallback 规则（如"发票"段）
                # 防止"合同、装箱单、发票、代理报关委托书.pdf"丢失发票项
                for rule in MATCH_RULES:
                    if not rule.get('fallback'):
                        continue
                    if _try_match(seg, rule) or _try_match(normalized, rule):
                        if rule['type'] not in matched:
                            matched.append(rule['type'])
                        seg_matched = True
                        break
            if not seg_matched:
                for rule in MATCH_RULES:
                    if rule.get('fallback'):
                        continue
                    if not _is_rule_active(rule, config):
                        continue
                    if _try_match(normalized, rule):
                        if rule['type'] not in matched:
                            matched.append(rule['type'])

    if not matched:
        for rule in MATCH_RULES:
            if rule.get('fallback'):
                continue
            if not _is_rule_active(rule, config):
                continue
            if _try_match(normalized, rule):
                if rule['type'] not in matched:
                    matched.append(rule['type'])

    if not matched:
        for rule in MATCH_RULES:
            if not rule.get('fallback'):
                continue
            if _try_match(name_without_ext, rule) or _try_match(normalized, rule):
                if rule['type'] not in matched:
                    matched.append(rule['type'])

    if '形式发票' in matched and 'PI' in matched:
        matched.remove('形式发票')

    return matched


KNOWN_SHORT_NAMES = {
    'pi', 'bl', 'so', 'ci', 'pl', 'awb', 'bw', 'lc',
    '提单', '合同', '发票', '箱单', '水单', '报关',
}


def needs_rename(filename: str) -> bool:
    """判断文件名是否需要自动重命名（UUID、纯数字、无意义名称）"""
    name = re.sub(r'\.[^.]+$', '', filename)
    if name.strip().lower() in KNOWN_SHORT_NAMES:
        return False
    if is_uuid_or_hash(filename):
        return True
    if re.match(r'^\d{6,}$', name):
        return True
    if len(name) < 4 and not re.search(r'[\u4e00-\u9fa5]', name):
        return True
    return False


def parse_batch_no(folder_name: str) -> str:
    """从文件夹名解析批次编号"""
    parts = folder_name.strip().split()
    return ' '.join(parts[:3])
