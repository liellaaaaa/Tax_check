"""
匹配规则常量 — 来源：3-4 WA305 HT250221A02 USD10800 退税资料.xlsx
"""

# ================================================================
# 文档审核要点（来源：Excel "注意点"列）
# severity: info=提示, warning=需人工确认, critical=关键缺失
# ================================================================
DOC_AUDIT_TIPS = {
    '出口发票': {'tips': [], 'severity': 'info'},
    '送货单': {'tips': ['客户名称、商品名称等信息和报关底单一致', '不能出现清远、新厂、旧厂等敏感字眼'], 'severity': 'warning'},
    '出口退税联': {'tips': [], 'severity': 'info'},
    '报关底单': {'tips': ['报关底单需要显示出口日期'], 'severity': 'warning'},
    '无纸化放行通知书': {'tips': [], 'severity': 'info'},
    '代理报关委托书': {'tips': ['注意有效期的合理性', '具备双方的信息和盖章'], 'severity': 'warning'},
    '入仓通知书/订舱确认书': {'tips': [], 'severity': 'info'},
    '码头收据': {'tips': ['可有可无'], 'severity': 'info'},
    'PI': {'tips': ['商品编码和报关底单一致', '具备双方的签名或盖章'], 'severity': 'warning'},
    '合同': {'tips': ['交易方式的描述要和报关底单一致', '保险条款：CIF由卖方承担；FOB/C&F由买方承担', '合同大写金额的规范描述'], 'severity': 'warning'},
    '装箱单': {'tips': [], 'severity': 'info'},
    '发票': {'tips': ['交易方式的描述要和报关底单一致'], 'severity': 'info'},
    '形式发票': {'tips': ['商品编码和报关底单一致', '具备双方的签名或盖章'], 'severity': 'warning'},
    '国内运输发票': {'tips': ['税率为9%或1%'], 'severity': 'warning'},
    '国内运输物流单': {'tips': [], 'severity': 'info'},
    '国内运输水单': {'tips': [], 'severity': 'info'},
    '货代发票': {
        'tips': [
            '根据报关底单的成交方式判断必传项',
            '除EXW外，其他成交方式都需要有报关费发票（一般纳税人6%、小规模3%、减免税率1%）',
            'CIF：海运费/空运费/陆运费其中一份且都是免税；保险费（1.保险公司开具免税发票；2.货代公司开的保险费：一般纳税人6%、小规模3%、减免税率1%）；港杂费又叫代理报关费（一般纳税人6%、小规模3%、减免税率1%）',
            'C&F：海运费/空运费/陆运费（免税）、港杂费（一般纳税人6%、小规模3%、减免税率1%）',
            'FOB：港杂费（一般纳税人6%、小规模3%、减免税率1%）',
            '以上方式都需要有国内运输发票（1%/9%税率）',
        ],
        'table': {
            'header': ['成交方式', '海/空/陆运费', '保险费', '港杂费', '报关费', '国内运输发票'],
            'rows': [
                ['EXW', '—', '—', '—', '—', '必（9%/1%）'],
                ['FOB', '—', '—', '必（6%/3%/1%）', '必（6%/3%/1%）', '必（9%/1%）'],
                ['C&F', '必（免税）', '—', '必（6%/3%/1%）', '必（6%/3%/1%）', '必（9%/1%）'],
                ['CIF', '必（免税）', '必（免税/6%/3%/1%）', '必（6%/3%/1%）', '必（6%/3%/1%）', '必（9%/1%）'],
            ],
        },
        'severity': 'critical',
    },
    '货代费用确认件': {'tips': [], 'severity': 'info'},
    '货代水单': {'tips': [], 'severity': 'info'},
    '提单/运单': {'tips': [
        '商品编码要和报关底单一致',
        '数量和重量与报关底单一致',
        '签名或者盖章；（报关底单运输方式=航空运输，则空运提单没有章）',
    ], 'severity': 'critical'},
    '保税核注清单': {'tips': ['需提供进口和出口两份'], 'severity': 'warning'},
    '出货图片': {'tips': [], 'severity': 'info'},
    '海运费': {'tips': ['免税发票（0%税率）'], 'severity': 'info'},
    '空运费': {'tips': ['免税发票（0%税率）'], 'severity': 'info'},
    '陆运费': {'tips': ['免税发票（0%税率）'], 'severity': 'info'},
    '港杂费': {'tips': ['又叫代理报关费', '一般纳税人6%、小规模3%、减免税率1%'], 'severity': 'info'},
    '报关费': {'tips': ['一般纳税人6%、小规模3%、减免税率1%'], 'severity': 'info'},
    '保险费': {'tips': ['保险公司：开具免税发票', '货代公司开的保险费：一般纳税人6%、小规模3%、减免税率1%'], 'severity': 'info'},
    '收汇水单': {'tips': ['可有可无'], 'severity': 'info'},
    '未退税证明': {'tips': [], 'severity': 'info'},
    '委托报关协议': {'tips': [
        '委托方核对：主要货物名称 = 报关底单.商品名称，HS编码 = 报关底单.商品编码',
        '被委托方核对：被委托方（名称）= 报关底单.申报单位，报关单编号 = 报关底单.海关编号',
        '具备双方的盖章',
    ], 'severity': 'warning'},
}

# ================================================================
# 文件名匹配规则
# ================================================================
MATCH_RULES = [
    # --- 货代发票子项 ---
    {'type': '海运费', 'keywords': ['海运费', '海运发票', 'ocean freight', 'sea freight'], 'aliases': [], 'group': '货代发票', 'priceTerm': ['C&F', 'CIF']},
    {'type': '空运费', 'keywords': ['空运费', '空运发票', 'air freight'], 'aliases': ['空运'], 'group': '货代发票', 'priceTerm': ['C&F', 'CIF']},
    {'type': '陆运费', 'keywords': ['陆运费', '陆运发票', 'land freight'], 'aliases': ['陆运'], 'group': '货代发票', 'priceTerm': ['C&F', 'CIF']},
    {'type': '港杂费', 'keywords': ['港杂费', '港杂发票', '港口杂费', 'port charges'], 'aliases': ['港杂'], 'group': '货代发票', 'priceTerm': ['FOB', 'C&F', 'CIF']},
    {'type': '报关费', 'keywords': ['报关费', '报关发票', 'customs clearance fee'], 'aliases': [], 'group': '货代发票', 'priceTerm': ['FOB', 'C&F', 'CIF']},
    {'type': '保险费', 'keywords': ['保险费', '保险发票', 'insurance', 'insurance premium'], 'aliases': ['保险'], 'group': '货代发票', 'priceTerm': ['CIF']},
    {'type': '国内运输发票', 'keywords': ['国内运输发票', '国内运输', 'domestic transport', '运费'], 'aliases': ['国内运输'], 'group': '货代发票', 'priceTerm': ['EXW', 'FOB', 'C&F', 'CIF']},
    # --- 拖车费 ---
    {'type': '国内运输物流单', 'keywords': ['国内运输物流', '运输物流单', '物流单'], 'aliases': ['物流单'], 'group': '拖车费', 'trailerRequired': True},
    {'type': '国内运输水单', 'keywords': ['国内运输水单'], 'aliases': ['国内水单'], 'group': '拖车费', 'trailerRequired': True},
    # --- 必传单据 ---
    {'type': '报关底单', 'keywords': ['报关底单', '报关单', '报关资料', 'customs declaration'], 'aliases': [], 'group': '必传单据'},
    {'type': '送货单', 'keywords': ['送货单', 'delivery note', 'delivery'], 'aliases': ['送货'], 'group': '必传单据'},
    {'type': '代理报关委托书', 'keywords': ['代理报关委托书', '报关委托书', 'customs power of attorney'], 'aliases': ['报关委托', '委托书'], 'group': '必传单据'},
    {'type': '委托报关协议', 'keywords': ['委托报关协议', '报关协议'], 'aliases': ['报关协议'], 'group': '必传单据'},
    {'type': 'PI', 'keywords': ['PI', 'pi'], 'aliases': ['proforma invoice', '形式发票', 'proforma'], 'group': '必传单据'},
    {'type': '形式发票', 'keywords': ['形式发票', 'proforma invoice', 'proforma'], 'aliases': ['PI', 'pi'], 'group': '必传单据'},
    {'type': '合同', 'keywords': ['合同', '销售合同', '采购合同', 'purchase contract', 'sales contract', 'agreement', '三方协议', '协议书', 'contract'], 'aliases': ['协议', '签约'], 'group': '必传单据'},
    {'type': '提单/运单', 'keywords': ['提单', '运单', 'bill of lading', 'b/l', 'air waybill', 'awb', '电放提单', 'telex release'], 'aliases': ['bl', '电放'], 'group': '必传单据'},
    {'type': '出口发票', 'keywords': ['出口发票', 'export invoice'], 'aliases': [], 'group': '必传单据'},
    {'type': '出口退税联', 'keywords': ['出口退税联', '退税联', 'tax refund'], 'aliases': [], 'group': '必传单据'},
    {'type': '无纸化放行通知书', 'keywords': ['无纸化放行', '放行通知', '电子放行'], 'aliases': ['放行'], 'group': '必传单据'},
    {'type': '入仓通知书/订舱确认书', 'keywords': ['入仓通知', '订舱确认', '入仓确认', '仓库通知', 'booking confirmation', '装船纸', 'booking'], 'aliases': ['订舱'], 'group': '必传单据'},
    {'type': '装箱单', 'keywords': ['装箱单', '箱单', 'packing list', 'packing'], 'aliases': ['箱单'], 'group': '必传单据'},
    {'type': '货代费用确认件', 'keywords': ['货代费用确认', '费用确认', '费用对账', '对账单', '对帐单', 'freight confirmation', '账单', 'debit note'], 'aliases': ['费用确认', '对账', '对帐'], 'group': '必传单据'},
    {'type': '货代水单', 'keywords': ['货代水单'], 'aliases': [], 'group': '必传单据'},
    {'type': '出货图片', 'keywords': ['出货图', '出货图片', '出货照片', '装货图', '装柜图', 'loading photo', '仓库图'], 'aliases': ['出货', '装货', '装柜', '入仓图', '仓图'], 'group': '必传单据'},
    {'type': '收汇水单', 'keywords': ['收汇水单', '外汇单', '收汇凭证', 'foreign exchange', 'forex'], 'aliases': ['外汇', '收汇'], 'group': '必传单据'},
    {'type': '未退税证明', 'keywords': ['未退税证明', '未退税'], 'aliases': [], 'group': '必传单据'},
    {'type': '码头收据', 'keywords': ['码头收据', '码头单', 'dock receipt'], 'aliases': ['码头'], 'group': '必传单据', 'optional': True},
    # --- 运输单据 ---
    {'type': '保税核注清单', 'keywords': ['保税核注', '核注清单', '保税清单'], 'aliases': ['保税'], 'group': '运输单据', 'transportRequired': '监管仓库'},
    # --- Fallback ---
    {'type': '发票', 'keywords': ['发票', 'invoice'], 'group': '必传单据', 'fallback': True},
]

# ================================================================
# 成交方式 → 货代发票子项映射
# ================================================================
PRICE_TERM_MAP = {
    'EXW': ['国内运输发票'],
    'FOB': ['港杂费', '报关费', '国内运输发票'],
    'C&F': ['海运费', '港杂费', '报关费', '国内运输发票'],
    'CIF': ['海运费', '保险费', '港杂费', '报关费', '国内运输发票'],
}

PRICE_TERM_DESC = {
    'EXW': '仅国内运输发票为必传',
    'FOB': '港杂费、报关费、国内运输发票为必传',
    'C&F': '海/空/陆运费、港杂费、报关费、国内运输发票为必传',
    'CIF': '海/空/陆运费、保险费、港杂费、报关费、国内运输发票均为必传',
}

# ================================================================
# 排除规则
# ================================================================
EXCLUDE_FILES = ['thumbs.db', '.ds_store', 'desktop.ini']
EXCLUDE_EXTENSIONS = ['.xlsx']

# ================================================================
# 文档类型 → 内容识别关键词
# 注意：classify_by_content 按关键词长度排序取最长匹配，
#       因此越长的关键词置信度越高，越不容易被误判。
# ================================================================
CONTENT_TYPE_KEYWORDS = {
    '报关底单': ['海关出口货物报关单', '出口报关单', '报关单号', '预录入编号'],
    '送货单': ['送货单', 'delivery note', '送货'],
    '提单/运单': ['Bill of Lading', 'B/L', '提单', '运单', 'Air Waybill', '船名航次', 'Vessel', 'Container'],
    'PI': ['Proforma Invoice', '形式发票', 'PI'],
    '合同': ['合同编号', 'Contract No', 'Contract No.', '销售合同', '采购合同'],
    '装箱单': ['Packing List', '装箱单', '箱单'],
    '发票': ['Invoice No', '发票号码', '发票编号', 'Commercial Invoice'],
    '出口发票': ['出口发票', 'Export Invoice'],
    '代理报关委托书': ['代理报关委托书', '报关委托书', '委托报关'],
    '委托报关协议': ['委托报关协议', '报关协议'],
    '出口退税联': ['出口退税联', '退税联'],
    '未退税证明': ['出口货物已补税/未退税证明', '未退税证明', '未退税'],
    '无纸化放行通知书': ['无纸化放行', '放行通知'],
    '入仓通知书/订舱确认书': ['入仓通知', '订舱确认', '入仓确认', 'Booking Notice', 'Booking No', 'Shipping Order'],
    '货代费用确认件': ['费用确认', '费用对账', 'Freight Confirmation', 'Debit Note', '借记通知'],
    '货代发票': ['经纪代理服务', '国际货物运输代理服务费', '货物运输代理服务费', '国际货物运输代理', '运输代理服务费'],
    '货代水单': ['网上银行电子回单', '电子回单号码', '货代水单'],
    '国内运输发票': ['国内运输', '运输发票'],
    '保险费': ['保险费', 'Insurance', '保费'],
    '海运费': ['海运费', 'Ocean Freight', 'Sea Freight'],
    '报关费': ['报关费', 'Customs Clearance'],
    '港杂费': ['港杂费', 'Port Charges'],
    '收汇水单': ['客户收付款入账通知', '托收收汇回单', '收汇回单', '收汇水单', '外汇回单', '收汇', 'Foreign Exchange'],
    '保税核注清单': ['保税核注', '核注清单'],
}
