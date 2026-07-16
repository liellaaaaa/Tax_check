// ================================================================
// Tax Document Checker - app.js
// ================================================================

// ================================================================
// 0. Document Audit Tips
// ================================================================
const DOC_AUDIT_TIPS = {
  '出口发票': { tips: ['客户名称、商品名称等信息和报关底单一致'], severity: 'info' },
  '送货单': { tips: ['客户名称、商品名称等信息和报关底单一致', '不能出现清远、新厂、旧厂等敏感字眼'], severity: 'info' },
  '出口退税联': { tips: [], severity: 'info' },
  '报关底单': { tips: ['需要显示出口日期'], severity: 'warning' },
  '无纸化放行通知书': { tips: [], severity: 'info' },
  '代理报关委托书': { tips: ['注意有效期的合理性', '具备双方的信息和盖章'], severity: 'warning' },
  '委托报关协议': { tips: [], severity: 'info' },
  '入仓通知书/订舱确认书': { tips: [], severity: 'info' },
  'PI': { tips: ['商品编码和报关底单一致', '具备双方的签名或盖章'], severity: 'warning' },
  '合同': { tips: ['交易方式的描述要和报关底单一致', '保险条款：CIF由卖方承担；FOB/C&F由买方承担', '合同大写金额的规范描述'], severity: 'warning' },
  '装箱单': { tips: [], severity: 'info' },
  '发票': { tips: ['交易方式的描述要和报关底单一致'], severity: 'info' },
  '形式发票': { tips: ['商品编码和报关底单一致', '具备双方的签名或盖章'], severity: 'warning' },
  '国内运输发票': { tips: ['税率为9%或1%'], severity: 'info' },
  '国内运输物流单': { tips: [], severity: 'info' },
  '国内运输水单': { tips: [], severity: 'info' },
  '货代发票': { tips: ['除EXW外需要报关费发票', 'CIF需要海运费/保险费/港杂费', 'C&F需要海运费/港杂费', 'FOB需要港杂费'], severity: 'critical' },
  '货代费用确认件': { tips: ['需确认费用明细'], severity: 'warning' },
  '货代水单': { tips: [], severity: 'info' },
  '提单/运单': { tips: ['商品编码要和报关底单一致', '需要签名或者盖章', '数量和重量与报关底单一致', '空运提单没有章'], severity: 'critical' },
  '保税核注清单': { tips: ['需提供进口和出口两份'], severity: 'warning' },
  '出货图片': { tips: [], severity: 'info' },
  '海运费': { tips: ['免税发票'], severity: 'info' },
  '空运费': { tips: ['免税发票'], severity: 'info' },
  '陆运费': { tips: ['免税发票'], severity: 'info' },
  '港杂费': { tips: ['一般纳税人6%、小规模3%、减免税率1%'], severity: 'info' },
  '报关费': { tips: ['一般纳税人6%、小规模3%、减免税率1%'], severity: 'info' },
  '保险费': { tips: ['保险公司：开具免税发票', '货代公司开的保险费：一般纳税人6%'], severity: 'info' },
  '收汇水单': { tips: ['可有可无'], severity: 'info' },
  '未退税证明': { tips: ['用于已退税货物的补充证明'], severity: 'info' },
};

// ================================================================
// 1. Matching Rules
// ================================================================
const MATCH_RULES = [
  { type: '海运费', keywords: ['海运费'], group: '货代发票', priceTerm: ['C&F','CIF'] },
  { type: '空运费', keywords: ['空运费'], group: '货代发票', priceTerm: ['C&F','CIF'] },
  { type: '陆运费', keywords: ['陆运费'], group: '货代发票', priceTerm: ['C&F','CIF'] },
  { type: '港杂费', keywords: ['港杂费'], group: '货代发票', priceTerm: ['FOB','C&F','CIF'] },
  { type: '报关费', keywords: ['报关费'], group: '货代发票', priceTerm: ['FOB','C&F','CIF'] },
  { type: '保险费', keywords: ['保险费'], group: '货代发票', priceTerm: ['CIF'] },
  { type: '国内运输发票', keywords: ['国内运输发票'], group: '货代发票', priceTerm: ['EXW','FOB','C&F','CIF'] },
  { type: '国内运输物流单', keywords: ['国内运输物流'], group: '拖车费', trailerRequired: true },
  { type: '国内运输水单', keywords: ['国内运输水单'], group: '拖车费', trailerRequired: true },
  { type: '报关底单', keywords: ['报关底单','报关单'], group: '必传单据' },
  { type: '送货单', keywords: ['送货单'], group: '必传单据' },
  { type: '代理报关委托书', keywords: ['代理报关委托书'], group: '必传单据' },
  { type: '委托报关协议', keywords: ['委托报关协议'], group: '必传单据' },
  { type: 'PI', keywords: ['PI'], group: '必传单据' },
  { type: '形式发票', keywords: ['形式发票'], group: '必传单据' },
  { type: '合同', keywords: ['合同','销售合同'], group: '必传单据' },
  { type: '提单/运单', keywords: ['提单','运单'], group: '必传单据' },
  { type: '出口发票', keywords: ['出口发票'], group: '必传单据' },
  { type: '出口退税联', keywords: ['出口退税联','退税联'], group: '必传单据' },
  { type: '无纸化放行通知书', keywords: ['无纸化放行','放行通知'], group: '必传单据' },
  { type: '入仓通知书/订舱确认书', keywords: ['入仓通知','订舱确认'], group: '必传单据' },
  { type: '装箱单', keywords: ['装箱单'], group: '必传单据' },
  { type: '货代费用确认件', keywords: ['货代费用确认','费用确认'], group: '必传单据' },
  { type: '货代水单', keywords: ['货代水单'], group: '必传单据' },
  { type: '出货图片', keywords: ['出货图','出货图片'], group: '必传单据' },
  { type: '收汇水单', keywords: ['收汇水单'], group: '必传单据' },
  { type: '未退税证明', keywords: ['未退税证明'], group: '必传单据' },
  { type: '保税核注清单', keywords: ['保税核注','核注清单'], group: '运输单据', transportRequired: '监管仓库' },
  { type: '发票', keywords: ['发票'], group: '必传单据', fallback: true },
];

// ================================================================
// 2. Freight Invoice Mapping
// ================================================================
const PRICE_TERM_MAP = {
  'EXW': ['国内运输发票'],
  'FOB': ['港杂费','报关费','国内运输发票'],
  'C&F': ['海运费','港杂费','报关费','国内运输发票'],
  'CIF': ['海运费','保险费','港杂费','报关费','国内运输发票'],
};

const PRICE_TERM_DESC = {
  'EXW': '仅国内运输发票为必传',
  'FOB': '港杂费、报关费、国内运输发票为必传',
  'C&F': '海/空/陆运费、港杂费、报关费、国内运输发票为必传',
  'CIF': '海/空/陆运费、保险费、港杂费、报关费、国内运输发票均为必传',
};

// ================================================================
// 3. Exclusions
// ================================================================
const EXCLUDE_FILES = ['thumbs.db', '.ds_store', 'desktop.ini'];
const EXCLUDE_EXTENSIONS = ['.xlsx'];

// ================================================================
// 4. State
// ================================================================
let workingSet = {
  batchNo: '',
  folderName: '',
  config: { priceTerm: 'CIF', transportTerm: '监管仓库', trailerHas: true },
  files: [],
  confirmedDocs: new Set(),
  skippedDocs: new Set(),
};
let fileIdCounter = 0;
let selectedDocType = null;
let selectedFileId = null;
let editingFileId = null;

// ================================================================
// 5. Working Set Operations
// ================================================================

function initWorkingSet(folderName, fileList) {
  workingSet.batchNo = parseBatchNo(folderName);
  workingSet.folderName = folderName;
  workingSet.files = [];
  workingSet.confirmedDocs = new Set();
  workingSet.skippedDocs = new Set();
  fileIdCounter = 0;
  selectedDocType = null;
  selectedFileId = null;

  for (const file of fileList) {
    const name = file.name.split('/').pop().split('\\').pop();
    const ext = name.substring(name.lastIndexOf('.')).toLowerCase();
    if (!ext) continue;
    if (EXCLUDE_FILES.includes(name.toLowerCase())) continue;
    if (EXCLUDE_EXTENSIONS.includes(ext)) continue;
    if (file.size === 0) continue;

    workingSet.files.push({
      id: ++fileIdCounter,
      originalName: name,
      currentName: name,
      blob: file,
      matchedTypes: [],
      status: 'pending',
    });
  }
  runDetection();
}

function parseBatchNo(folderName) {
  const parts = folderName.trim().split(/\s+/);
  return parts.slice(0, 3).join(' ');
}

function addToWorkingSet(fileList) {
  for (const file of fileList) {
    const name = file.name.split('/').pop().split('\\').pop();
    const ext = name.substring(name.lastIndexOf('.')).toLowerCase();
    if (!ext) continue;
    if (EXCLUDE_FILES.includes(name.toLowerCase())) continue;
    if (EXCLUDE_EXTENSIONS.includes(ext)) continue;
    if (file.size === 0) continue;

    workingSet.files.push({
      id: ++fileIdCounter,
      originalName: name,
      currentName: name,
      blob: file,
      matchedTypes: [],
      status: 'pending',
    });
  }
  runDetection();
}

function removeFromWorkingSet(fileId) {
  const file = workingSet.files.find(f => f.id === fileId);
  if (file) file.status = 'removed';
  if (selectedFileId === fileId) selectedFileId = null;
  if (selectedDocType === `file_${fileId}`) selectedDocType = null;
  runDetection();
}

// ================================================================
// 6. Filename Matching
// ================================================================

function matchFilename(filename) {
  const nameWithoutExt = filename.replace(/\.[^.]+$/, '');
  const segments = nameWithoutExt.split('、');
  const matched = [];
  const { priceTerm, transportTerm, trailerHas } = workingSet.config;

  for (const seg of segments) {
    let segMatched = false;
    for (const rule of MATCH_RULES) {
      if (rule.fallback) continue;
      if (rule.priceTerm && !rule.priceTerm.includes(priceTerm)) continue;
      if (rule.transportRequired && rule.transportRequired !== transportTerm) continue;
      if (rule.trailerRequired && !trailerHas) continue;
      if (rule.keywords.some(kw => seg.includes(kw))) {
        if (!matched.includes(rule.type)) matched.push(rule.type);
        segMatched = true;
      }
    }
    if (!segMatched) {
      for (const rule of MATCH_RULES) {
        if (!rule.fallback) continue;
        if (rule.keywords.some(kw => nameWithoutExt.includes(kw))) {
          if (!matched.includes(rule.type)) matched.push(rule.type);
        }
      }
    }
  }
  return matched;
}

// ================================================================
// 7. Expected Documents
// ================================================================

function buildExpectedDocs() {
  const { priceTerm, transportTerm, trailerHas } = workingSet.config;
  const base = [
    '报关底单','送货单','代理报关委托书','委托报关协议','PI',
    '合同','提单/运单','出口发票','出口退税联','无纸化放行通知书',
    '入仓通知书/订舱确认书','装箱单','货代费用确认件','货代水单','出货图片'
  ];
  const fees = PRICE_TERM_MAP[priceTerm] || [];
  const trailer = trailerHas ? ['国内运输物流单','国内运输水单'] : [];
  const transport = transportTerm === '监管仓库' ? ['保税核注清单'] : [];
  return { base, fees, trailer, transport };
}

// ================================================================
// 8. Detection
// ================================================================

function runDetection() {
  const matchedTypeSet = new Set();

  for (const file of workingSet.files) {
    if (file.status === 'removed') continue;
    const types = matchFilename(file.currentName);
    if (types.length > 0) {
      file.matchedTypes = types;
      file.status = 'matched';
      types.forEach(t => matchedTypeSet.add(t));
    } else {
      file.matchedTypes = [];
      file.status = 'unrecognized';
    }
  }

  autoInferConfig(matchedTypeSet);
  const expected = buildExpectedDocs();
  renderChecklist(expected, matchedTypeSet);
  renderDetail();
  updateExportButton(matchedTypeSet);
}

function autoInferConfig(matchedTypeSet) {
  let changed = false;
  if (matchedTypeSet.has('保税核注清单') && workingSet.config.transportTerm !== '监管仓库') {
    workingSet.config.transportTerm = '监管仓库';
    document.getElementById('sel-transport-term').value = '监管仓库';
    changed = true;
  }
  if ((matchedTypeSet.has('国内运输物流单') || matchedTypeSet.has('国内运输水单')) && !workingSet.config.trailerHas) {
    workingSet.config.trailerHas = true;
    document.getElementById('sel-trailer').value = 'true';
    changed = true;
  }
  if (changed) toast('已根据文件自动推断配置');
}

// ================================================================
// 9. Render - Checklist
// ================================================================

function renderChecklist(expected, matchedTypeSet) {
  const list = document.getElementById('master-list');
  const configBar = document.getElementById('config-bar');
  const detailEmpty = document.getElementById('detail-empty');
  const detailContent = document.getElementById('detail-content');

  if (workingSet.files.length === 0) {
    list.innerHTML = '<div class="empty-hint">请先导入文件夹</div>';
    configBar.style.display = 'none';
    detailEmpty.style.display = 'flex';
    detailContent.style.display = 'none';
    return;
  }

  configBar.style.display = 'block';

  const allDocs = [...expected.base, ...expected.fees, ...expected.trailer, ...expected.transport];
  const confirmedCount = allDocs.filter(d => workingSet.confirmedDocs.has(d) && matchedTypeSet.has(d)).length;
  const missingDocs = allDocs.filter(d => !matchedTypeSet.has(d) && !workingSet.skippedDocs.has(d));
  const unrecognizedFiles = workingSet.files.filter(f => f.status !== 'removed' && f.status !== 'matched');

  let html = `<div class="checklist-stats">
    <span class="stat-missing">${missingDocs.length} 缺失</span>
    <span class="stat-divider">|</span>
    <span class="stat-risk">${allDocs.filter(d => !workingSet.confirmedDocs.has(d) && matchedTypeSet.has(d)).length} 待确认</span>
    <span class="stat-divider">|</span>
    <span class="stat-unrec">${unrecognizedFiles.length} 未识别</span>
    <span class="stat-divider">|</span>
    <span class="stat-summary">${confirmedCount} / ${allDocs.length} 项已确认 · 4 类分组</span>
  </div>`;

  html += renderDocGroup('必传单据', expected.base, matchedTypeSet);
  html += renderFreightGroup(expected.fees, matchedTypeSet);
  html += renderTrailerGroup(expected.trailer, matchedTypeSet);
  html += renderTransportGroup(expected.transport, matchedTypeSet);

  if (unrecognizedFiles.length > 0) {
    html += `<div class="doc-group">
      <div class="doc-group-header warning">
        <span>未识别</span>
        <span class="doc-group-badge warning">${unrecognizedFiles.length}</span>
      </div>
      <div class="doc-group-body">`;
    for (const f of unrecognizedFiles) {
      html += renderFileItem(f, null);
    }
    html += '</div></div>';
  }

  list.innerHTML = html;
}

function renderFileItem(file, docType) {
  const isConfirmed = docType ? workingSet.confirmedDocs.has(docType) : false;
  const isSelected = selectedFileId === file.id;
  const isEditing = editingFileId === file.id;

  let statusClass = 'pending';
  let icon = '!';
  if (file.status === 'unrecognized') { statusClass = 'missing'; icon = '⚠'; }
  else if (isConfirmed) { statusClass = 'confirmed'; icon = '✓'; }

  const nameHtml = isEditing
    ? `<input class="doc-rename-input" value="${esc(file.currentName)}" onblur="finishRename(${file.id}, this.value)" onkeydown="if(event.key==='Enter')this.blur();if(event.key==='Escape'){cancelRename();}" autofocus>`
    : `<span class="doc-name" title="${esc(file.currentName)}">${esc(file.currentName)}</span>`;

  const typeTag = docType ? `<span class="file-tag">${docType}</span>` : '';

  return `<div class="doc-item ${statusClass} ${isSelected ? 'selected' : ''}" onclick="selectFile(${file.id}, '${esc(docType || '')}')" ondblclick="startRename(${file.id})">
    <span class="doc-status-icon ${statusClass}">${icon}</span>
    ${nameHtml}
    ${typeTag}
    <div class="doc-item-actions">
      ${docType ? (isConfirmed
        ? `<button class="doc-btn-confirm confirmed" onclick="event.stopPropagation(); unconfirmDocType('${esc(docType)}')">✓ 已确认</button>`
        : `<button class="doc-btn-confirm" onclick="event.stopPropagation(); confirmDocType('${esc(docType)}')">确认</button>`)
        : `<button class="doc-btn-confirm missing" onclick="event.stopPropagation(); removeFromWorkingSet(${file.id})">删除</button>`
      }
    </div>
  </div>`;
}

function renderDocGroup(title, docs, matchedTypeSet) {
  const allFiles = workingSet.files.filter(f => f.status !== 'removed');
  const matched = docs.filter(d => matchedTypeSet.has(d));
  const missing = docs.filter(d => !matchedTypeSet.has(d) && !workingSet.skippedDocs.has(d));
  const skipped = docs.filter(d => workingSet.skippedDocs.has(d));

  let html = `<div class="doc-group">
    <div class="doc-group-header success">
      <span>${title}</span>
      <span class="doc-group-badge ${matched.length === docs.length ? 'success' : 'warning'}">${matched.length} / ${docs.length}</span>
    </div>
    <div class="doc-group-body">`;

  for (const doc of matched) {
    const files = allFiles.filter(f => f.matchedTypes.includes(doc));
    for (const file of files) {
      html += renderFileItem(file, doc);
    }
  }

  for (const doc of missing) {
    html += `<div class="doc-item missing" onclick="selectDocType('${esc(doc)}')">
      <span class="doc-status-icon missing">✕</span>
      <span class="doc-name">${doc}</span>
      <div class="doc-item-actions">
        <button class="doc-btn-confirm missing" onclick="event.stopPropagation()">缺失</button>
      </div>
    </div>`;
  }

  for (const doc of skipped) {
    html += `<div class="doc-item skipped">
      <span class="doc-status-icon skipped">○</span>
      <span class="doc-name struck">${doc}</span>
      <span class="doc-action skip-label">已跳过</span>
    </div>`;
  }

  html += '</div></div>';
  return html;
}

function renderFreightGroup(fees, matchedTypeSet) {
  const priceTerm = workingSet.config.priceTerm;
  const priceDesc = PRICE_TERM_DESC[priceTerm] || '';
  const allFiles = workingSet.files.filter(f => f.status !== 'removed');

  let html = `<div class="doc-group">
    <div class="doc-group-header freight">
      <span>货代发票</span>
      <span class="doc-group-config">
        成交方式为
        <select class="doc-config-select" onchange="updateConfig('priceTerm', this.value)" onclick="event.stopPropagation()">
          <option value="EXW" ${priceTerm === 'EXW' ? 'selected' : ''}>EXW</option>
          <option value="FOB" ${priceTerm === 'FOB' ? 'selected' : ''}>FOB</option>
          <option value="C&F" ${priceTerm === 'C&F' ? 'selected' : ''}>C&F</option>
          <option value="CIF" ${priceTerm === 'CIF' ? 'selected' : ''}>CIF</option>
        </select>
      </span>
    </div>
    <div class="doc-group-hint">${priceDesc}</div>
    <div class="doc-group-body">`;

  for (const fee of fees) {
    const files = allFiles.filter(f => f.matchedTypes.includes(fee));
    if (files.length > 0) {
      for (const file of files) {
        html += renderFileItem(file, fee);
      }
    } else {
      html += `<div class="doc-item missing" onclick="selectDocType('${esc(fee)}')">
        <span class="doc-status-icon missing">✕</span>
        <span class="doc-name">${fee}</span>
        <div class="doc-item-actions">
          <button class="doc-btn-confirm missing" onclick="event.stopPropagation()">缺失</button>
        </div>
      </div>`;
    }
  }

  html += '</div></div>';
  return html;
}

function renderTrailerGroup(trailer, matchedTypeSet) {
  const trailerHas = workingSet.config.trailerHas;
  const allFiles = workingSet.files.filter(f => f.status !== 'removed');

  let html = `<div class="doc-group">
    <div class="doc-group-header trailer">
      <span>拖车费</span>
      <span class="doc-group-config">
        <select class="doc-config-select" onchange="updateConfig('trailerHas', this.value === 'true')" onclick="event.stopPropagation()">
          <option value="true" ${trailerHas ? 'selected' : ''}>存在</option>
          <option value="false" ${!trailerHas ? 'selected' : ''}>不存在</option>
        </select>
      </span>
    </div>
    <div class="doc-group-body">`;

  if (trailerHas) {
    for (const doc of trailer) {
      const files = allFiles.filter(f => f.matchedTypes.includes(doc));
      if (files.length > 0) {
        for (const file of files) {
          html += renderFileItem(file, doc);
        }
      } else {
        html += `<div class="doc-item missing" onclick="selectDocType('${esc(doc)}')">
          <span class="doc-status-icon missing">✕</span>
          <span class="doc-name">${doc}</span>
          <div class="doc-item-actions">
            <button class="doc-btn-confirm missing" onclick="event.stopPropagation()">缺失</button>
          </div>
        </div>`;
      }
    }
  } else {
    html += '<div class="doc-item disabled"><span class="doc-name" style="color: var(--text-muted);">拖车费不存在，相关单据无需提供</span></div>';
  }

  html += '</div></div>';
  return html;
}

function renderTransportGroup(transport, matchedTypeSet) {
  const transportTerm = workingSet.config.transportTerm;
  const allFiles = workingSet.files.filter(f => f.status !== 'removed');

  let html = `<div class="doc-group">
    <div class="doc-group-header transport">
      <span>运输方式为</span>
      <span class="doc-group-config">
        <select class="doc-config-select" onchange="updateConfig('transportTerm', this.value)" onclick="event.stopPropagation()">
          <option value="监管仓库" ${transportTerm === '监管仓库' ? 'selected' : ''}>监管仓库</option>
          <option value="其他" ${transportTerm !== '监管仓库' ? 'selected' : ''}>其他</option>
        </select>
      </span>
    </div>
    <div class="doc-group-body">`;

  if (transportTerm === '监管仓库') {
    const importFiles = allFiles.filter(f => f.matchedTypes.includes('保税核注清单'));
    const isConfirmed = workingSet.confirmedDocs.has('保税核注清单');

    if (importFiles.length > 0) {
      for (const file of importFiles) {
        html += renderFileItem(file, '保税核注清单');
      }
    } else {
      html += `<div class="doc-item missing" onclick="selectDocType('保税核注清单')">
        <span class="doc-status-icon missing">✕</span>
        <span class="doc-name">保税核注清单（进口+出口）</span>
        <div class="doc-item-actions">
          <button class="doc-btn-confirm missing" onclick="event.stopPropagation()">缺失</button>
        </div>
      </div>`;
    }
  } else {
    html += '<div class="doc-item disabled"><span class="doc-name" style="color: var(--text-muted);">非监管仓库，无需保税核注清单</span></div>';
  }

  html += '</div></div>';
  return html;
}

// ================================================================
// 10. Rename
// ================================================================

function startRename(fileId) {
  editingFileId = fileId;
  runDetection();
  setTimeout(() => {
    const input = document.querySelector('.doc-rename-input');
    if (input) { input.focus(); input.select(); }
  }, 10);
}

function finishRename(fileId, newName) {
  const file = workingSet.files.find(f => f.id === fileId);
  if (file && newName.trim()) {
    file.currentName = newName.trim();
    toast(`已改名为: ${file.currentName}`);
  }
  editingFileId = null;
  runDetection();
}

function cancelRename() {
  editingFileId = null;
  runDetection();
}

// ================================================================
// 11. Render - Detail
// ================================================================

function renderDetail() {
  const empty = document.getElementById('detail-empty');
  const content = document.getElementById('detail-content');

  if (!selectedFileId) {
    empty.style.display = 'flex';
    content.style.display = 'none';
    return;
  }

  const file = workingSet.files.find(f => f.id === selectedFileId);
  if (!file || file.status === 'removed') {
    selectedFileId = null;
    empty.style.display = 'flex';
    content.style.display = 'none';
    return;
  }

  empty.style.display = 'none';
  content.style.display = 'flex';

  const docType = file.matchedTypes[0] || '未识别';
  document.getElementById('detail-file-name').textContent = file.currentName;
  document.getElementById('detail-file-meta').textContent = `${formatFileSize(file.blob.size)} | ${file.blob.type || '未知'}`;
  document.getElementById('detail-file-tags').innerHTML = file.matchedTypes.map(t => `<span class="file-tag">${t}</span>`).join('') || '<span class="file-tag" style="background:var(--warning-bg);color:#92400e;">未识别</span>';

  // Audit tips
  const tipInfo = DOC_AUDIT_TIPS[docType];
  if (tipInfo && tipInfo.tips.length > 0) {
    const cls = tipInfo.severity === 'critical' ? 'tip-critical' : tipInfo.severity === 'warning' ? 'tip-warning' : 'tip-info';
    const icon = tipInfo.severity === 'critical' ? '⚠️' : tipInfo.severity === 'warning' ? '⚡' : '💡';
    document.getElementById('detail-audit').innerHTML = `<div class="audit-tip-card ${cls}">
      <div class="audit-tip-header"><span class="audit-tip-icon">${icon}</span><span class="audit-tip-title">${docType} 审核要点</span></div>
      <ul class="audit-tip-list">${tipInfo.tips.map(t => `<li>${esc(t)}</li>`).join('')}</ul>
    </div>`;
  } else {
    document.getElementById('detail-audit').innerHTML = '<div class="audit-tip-empty">该文件类型无需特别审核</div>';
  }

  // Preview
  const preview = document.getElementById('detail-preview');
  const oldImgs = preview.querySelectorAll('img');
  const oldIframes = preview.querySelectorAll('iframe');
  oldImgs.forEach(img => { if (img.src.startsWith('blob:')) URL.revokeObjectURL(img.src); });
  oldIframes.forEach(iframe => { if (iframe.src.startsWith('blob:')) URL.revokeObjectURL(iframe.src); });

  const ext = file.currentName.substring(file.currentName.lastIndexOf('.')).toLowerCase();
  const imageExts = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg'];
  const pdfExts = ['.pdf'];

  if (imageExts.includes(ext)) {
    const url = URL.createObjectURL(file.blob);
    preview.innerHTML = `<img src="${url}" class="detail-preview-image" onclick="previewFile(${file.id})">`;
  } else if (pdfExts.includes(ext)) {
    const url = URL.createObjectURL(file.blob);
    preview.innerHTML = `<iframe src="${url}" class="detail-preview-pdf"></iframe>`;
  } else {
    preview.innerHTML = `<div class="detail-preview-placeholder" onclick="previewFile(${file.id})">
      <div class="preview-icon">📄</div><p>${esc(file.currentName)}</p><p class="preview-ext">点击预览</p>
    </div>`;
  }
}

// ================================================================
// 12. Export
// ================================================================

function updateExportButton(matchedTypeSet) {
  const expected = buildExpectedDocs();
  const allDocs = [...expected.base, ...expected.fees, ...expected.trailer, ...expected.transport];
  const confirmedCount = allDocs.filter(d => workingSet.confirmedDocs.has(d) && matchedTypeSet.has(d)).length;
  const missingCount = allDocs.filter(d => !matchedTypeSet.has(d) && !workingSet.skippedDocs.has(d)).length;
  const allResolved = missingCount === 0 || workingSet.skippedDocs.size >= missingCount;
  document.getElementById('btn-export-nav').disabled = !(allResolved && confirmedCount > 0 && workingSet.files.length > 0);
}

async function exportZip() {
  const zip = new JSZip();
  const exported = new Set();
  for (const file of workingSet.files) {
    if (file.status === 'removed') continue;
    const hasConfirmed = file.matchedTypes.some(t => workingSet.confirmedDocs.has(t));
    if (!hasConfirmed) continue;
    const key = `${file.blob.size}_${file.originalName}`;
    if (exported.has(key)) continue;
    exported.add(key);
    zip.file(file.currentName, file.blob);
  }
  const blob = await zip.generateAsync({ type: 'blob' });
  saveAs(blob, `${workingSet.folderName}.zip`);
  toast(`已导出 ${exported.size} 个文件`);
}

// ================================================================
// 13. Actions
// ================================================================

function selectFile(fileId, docType) {
  selectedFileId = fileId;
  selectedDocType = docType || `file_${fileId}`;
  const matchedTypeSet = new Set();
  workingSet.files.forEach(f => { if (f.status !== 'removed') f.matchedTypes.forEach(t => matchedTypeSet.add(t)); });
  renderChecklist(buildExpectedDocs(), matchedTypeSet);
  renderDetail();
}

function selectDocType(docType) {
  selectedDocType = docType;
  selectedFileId = null;
  const files = workingSet.files.filter(f => f.status !== 'removed' && f.matchedTypes.includes(docType));
  if (files.length > 0) selectedFileId = files[0].id;
  const matchedTypeSet = new Set();
  workingSet.files.forEach(f => { if (f.status !== 'removed') f.matchedTypes.forEach(t => matchedTypeSet.add(t)); });
  renderChecklist(buildExpectedDocs(), matchedTypeSet);
  renderDetail();
}

function updateConfig(key, value) {
  workingSet.config[key] = value;
  workingSet.skippedDocs = new Set();
  toast(key === 'priceTerm' ? `成交方式: ${value}` : key === 'transportTerm' ? `运输方式: ${value}` : `拖车费: ${value ? '存在' : '不存在'}`);
  runDetection();
}

function confirmDocType(docType) {
  workingSet.confirmedDocs.add(docType);
  toast(`已确认: ${docType}`);
  runDetection();
}

function unconfirmDocType(docType) {
  workingSet.confirmedDocs.delete(docType);
  toast(`已取消确认: ${docType}`);
  runDetection();
}

function skipDoc(docType) {
  workingSet.skippedDocs.add(docType);
  toast(`已跳过: ${docType}`);
  runDetection();
}

// ================================================================
// 14. Utilities
// ================================================================

function esc(s) {
  return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}

let toastTimer = null;
function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 3000);
}

function formatFileSize(bytes) {
  if (bytes === 0) return '0 B';
  const k = 1024, sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// ================================================================
// 15. Events
// ================================================================

document.addEventListener('DOMContentLoaded', () => {
  const folderInput = document.getElementById('folder-input');
  const supplementInput = document.getElementById('supplement-input');
  const dropZone = document.getElementById('drop-zone');

  document.getElementById('btn-import').addEventListener('click', () => folderInput.click());
  folderInput.addEventListener('change', (e) => {
    const files = Array.from(e.target.files);
    if (!files.length) return;
    const folderName = (files[0].webkitRelativePath || '').split('/')[0] || '未命名';
    initWorkingSet(folderName, files);
    document.getElementById('batch-info').textContent = workingSet.batchNo;
    toast(`已导入 ${workingSet.files.length} 个文件`);
  });

  dropZone.addEventListener('click', () => supplementInput.click());
  dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('dragover'); });
  dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
  dropZone.addEventListener('drop', (e) => {
    e.preventDefault(); dropZone.classList.remove('dragover');
    const files = Array.from(e.dataTransfer.files);
    if (files.length) { addToWorkingSet(files); toast(`已补充 ${files.length} 个文件`); }
  });
  supplementInput.addEventListener('change', (e) => {
    const files = Array.from(e.target.files);
    if (files.length) { addToWorkingSet(files); toast(`已补充 ${files.length} 个文件`); }
  });

  document.getElementById('btn-export-nav').addEventListener('click', exportZip);
  document.getElementById('preview-modal').addEventListener('click', (e) => { if (e.target === e.currentTarget) closePreview(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { if (editingFileId) cancelRename(); else closePreview(); } });
});

// ================================================================
// 16. Preview
// ================================================================

function previewCurrentFile() {
  if (selectedFileId) previewFile(selectedFileId);
}

function previewFile(fileId) {
  const file = workingSet.files.find(f => f.id === fileId);
  if (!file) return;
  const modal = document.getElementById('preview-modal');
  document.getElementById('preview-title').textContent = file.currentName;
  document.getElementById('preview-file-info').textContent = `${formatFileSize(file.blob.size)} | ${file.blob.type || '未知'}`;

  const ext = file.currentName.substring(file.currentName.lastIndexOf('.')).toLowerCase();
  const body = document.getElementById('preview-body');
  if (['.jpg','.jpeg','.png','.gif','.bmp','.webp','.svg'].includes(ext)) {
    body.innerHTML = `<img src="${URL.createObjectURL(file.blob)}" class="preview-image">`;
  } else if (ext === '.pdf') {
    body.innerHTML = `<iframe src="${URL.createObjectURL(file.blob)}" class="preview-pdf"></iframe>`;
  } else {
    body.innerHTML = `<div class="preview-placeholder"><div class="preview-icon">📄</div><p>不支持预览</p></div>`;
  }
  modal.classList.add('show');
}

function closePreview() {
  const body = document.getElementById('preview-body');
  body.querySelectorAll('img,iframe').forEach(el => { if (el.src.startsWith('blob:')) URL.revokeObjectURL(el.src); });
  body.innerHTML = '';
  document.getElementById('preview-modal').classList.remove('show');
}
