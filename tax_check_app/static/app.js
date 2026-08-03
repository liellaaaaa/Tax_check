// ================================================================
// Tax Document Checker - app.js (Python 后端版)
// ================================================================

// ================================================================
// 0. State
// ================================================================
let state = {
  sessionId: null,
  batchNo: '',
  folderName: '',
  config: { priceTerm: 'CIF', transportTerm: '监管仓库', trailerHas: true },
  files: [],
  confirmedDocs: new Set(),
  skippedDocs: new Set(),
  autoPriceTerm: false,
  auditTips: {},
  expected: null,
  allDocs: [],
  matchedTypeSet: new Set(),
  missingDocs: [],
  priceTermDesc: '',
};

let selectedFileId = null;
let selectedDocType = null;
let editingFileId = null;

// ================================================================
// 1. API Helpers
// ================================================================
async function api(url, options = {}) {
  const resp = await fetch(url, options);
  if (!resp.ok) {
    const err = await resp.text();
    throw new Error(err || resp.statusText);
  }
  return resp.json();
}

async function apiPost(url, data) {
  return api(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
}

function applyResponse(data) {
  state.sessionId = data.sessionId;
  state.batchNo = data.batchNo;
  state.config = data.config;
  state.files = data.files;
  state.confirmedDocs = new Set(data.confirmedDocs);
  state.skippedDocs = new Set(data.skippedDocs);
  state.autoPriceTerm = data.autoPriceTerm;
  state.auditTips = data.auditTips || {};
  state.expected = data.expected;
  state.allDocs = data.allDocs;
  state.matchedTypeSet = new Set(data.matchedTypeSet);
  state.missingDocs = data.missingDocs;
  state.optionalDocs = data.optionalDocs || [];
  state.priceTermDesc = data.priceTermDesc;
  state.validation = data.validation || {};
}

// ================================================================
// 2. Import
// ================================================================
async function importFolder(fileList, folderName) {
  const formData = new FormData();
  for (const file of fileList) {
    const relPath = file.webkitRelativePath || file.name;
    formData.append('files', file, relPath);
  }
  formData.append('folder_name', folderName);

  try {
    const data = await api('/api/import', {
      method: 'POST',
      body: formData,
    });
    applyResponse(data);
    document.getElementById('batch-info').textContent = state.batchNo;

    let msg = `已导入 ${state.files.length} 个文件`;
    if (data.renamedCount > 0) {
      msg += `，已自动命名 ${data.renamedCount} 个文件`;
    }
    if (data.autoPriceTerm) {
      const term = state.config.priceTerm;
      msg += `，自动识别成交方式: ${term}`;
    }
    toast(msg);

    renderAll();
  } catch (e) {
    toast('导入失败: ' + e.message);
  }
}

// ================================================================
// 3. Supplement
// ================================================================
async function supplementFiles(fileList) {
  if (!state.sessionId) return;
  const formData = new FormData();
  for (const file of fileList) {
    formData.append('files', file, file.name);
  }

  try {
    const data = await api(`/api/supplement/${state.sessionId}`, {
      method: 'POST',
      body: formData,
    });
    applyResponse(data);
    toast(`已补充 ${fileList.length} 个文件`);
    renderAll();
  } catch (e) {
    toast('补充失败: ' + e.message);
  }
}

// ================================================================
// 4. Config
// ================================================================
async function updateConfig(key, value) {
  if (!state.sessionId) return;
  state.config[key] = value;

  try {
    const data = await apiPost(`/api/config/${state.sessionId}`, state.config);
    applyResponse(data);
    toast(key === 'priceTerm' ? `成交方式: ${value}` : key === 'transportTerm' ? `运输方式: ${value}` : `拖车费: ${value ? '存在' : '不存在'}`);
    renderAll();
  } catch (e) {
    toast('更新配置失败');
  }
}

// ================================================================
// 5. Confirm / Unconfirm
// ================================================================
function getOrderedMatchedDocs() {
  const expected = state.expected;
  if (!expected) return [];
  const matched = state.matchedTypeSet;
  const order = [];
  for (const d of (expected.base || [])) { if (matched.has(d)) order.push(d); }
  for (const d of (expected.optional || [])) { if (matched.has(d)) order.push(d); }
  for (const d of (expected.fees || [])) { if (matched.has(d)) order.push(d); }
  for (const d of (expected.trailer || [])) { if (matched.has(d)) order.push(d); }
  for (const d of (expected.transport || [])) { if (matched.has(d)) order.push(d); }
  return order;
}

function autoSelectNextUnconfirmed(currentDocType) {
  const ordered = getOrderedMatchedDocs();
  const currentIdx = ordered.indexOf(currentDocType);
  let nextDoc = null;

  for (let i = currentIdx + 1; i < ordered.length; i++) {
    if (!state.confirmedDocs.has(ordered[i])) { nextDoc = ordered[i]; break; }
  }
  if (!nextDoc) {
    nextDoc = ordered.find(d => !state.confirmedDocs.has(d)) || null;
  }
  if (!nextDoc) return;

  const files = state.files.filter(f => f.status !== 'removed' && f.matchedTypes.includes(nextDoc));
  if (files.length > 0) {
    selectedFileId = files[0].id;
    selectedDocType = nextDoc;
  }
}

function scrollToSelected() {
  requestAnimationFrame(() => {
    const el = document.querySelector('#master-list .doc-item.selected');
    if (el) el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  });
}

async function confirmDocType(docType) {
  if (!state.sessionId) return;
  try {
    const data = await apiPost(`/api/confirm/${state.sessionId}`, { docType });
    applyResponse(data);
    toast(`已确认: ${docType}`);
    autoSelectNextUnconfirmed(docType);
    renderAll();
    scrollToSelected();
  } catch (e) {
    toast('操作失败');
  }
}

async function unconfirmDocType(docType) {
  if (!state.sessionId) return;
  try {
    const data = await apiPost(`/api/unconfirm/${state.sessionId}`, { docType });
    applyResponse(data);
    toast(`已取消确认: ${docType}`);
    renderAll();
  } catch (e) {
    toast('操作失败');
  }
}

// ================================================================
// 6. Rename
// ================================================================
async function finishRename(fileId, newName) {
  if (!state.sessionId || !newName.trim()) {
    editingFileId = null;
    renderAll();
    return;
  }
  try {
    const data = await apiPost(`/api/rename/${state.sessionId}/${fileId}`, { newName: newName.trim() });
    applyResponse(data);
    toast(`已改名为: ${newName.trim()}`);
    editingFileId = null;
    renderAll();
  } catch (e) {
    toast('改名失败');
    editingFileId = null;
    renderAll();
  }
}

function cancelRename() {
  editingFileId = null;
  renderAll();
}

// ================================================================
// 7. Manual Classify
// ================================================================
async function manualClassify(fileId, docType) {
  if (!state.sessionId || !docType) return;
  try {
    const data = await apiPost(`/api/classify/${state.sessionId}/${fileId}`, { docType });
    applyResponse(data);
    const f = state.files.find(f => f.id === fileId);
    toast(`已手动分类: ${f ? f.currentName : ''} → ${docType}`);
    renderAll();
  } catch (e) {
    toast('分类失败');
  }
}

// ================================================================
// 8. Delete
// ================================================================
async function deleteFile(fileId) {
  if (!state.sessionId) return;
  try {
    const data = await api(`/api/file/${state.sessionId}/${fileId}`, { method: 'DELETE' });
    applyResponse(data);
    if (selectedFileId === fileId) selectedFileId = null;
    toast('已删除');
    renderAll();
  } catch (e) {
    toast('删除失败');
  }
}

// ================================================================
// 9. Export
// ================================================================
async function exportZip() {
  if (!state.sessionId) return;
  try {
    const resp = await fetch(`/api/export/${state.sessionId}`, { method: 'POST' });
    if (!resp.ok) throw new Error('导出失败');
    const blob = await resp.blob();
    const cd = resp.headers.get('content-disposition') || '';
    let filename = `${state.folderName || '退税资料'}.zip`;
    const match = cd.match(/filename\*?=(?:UTF-8''|"?)([^";]+)/i);
    if (match) filename = decodeURIComponent(match[1].replace(/"/g, ''));

    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
    toast('已导出');
  } catch (e) {
    toast('导出失败: ' + e.message);
  }
}

// ================================================================
// 10. Render - Checklist
// ================================================================
function renderAll() {
  renderChecklist();
  renderDetail();
  updateExportButton();
}

function renderChecklist() {
  const list = document.getElementById('master-list');

  if (!state.files.length) {
    list.innerHTML = '<div class="empty-hint">请先导入文件夹</div>';
    return;
  }

  const expected = state.expected;
  if (!expected) return;

  const allDocs = state.allDocs;
  const matchedTypeSet = state.matchedTypeSet;
  const confirmedCount = allDocs.filter(d => state.confirmedDocs.has(d) && matchedTypeSet.has(d)).length;
  const missingDocs = allDocs.filter(d => !matchedTypeSet.has(d) && !state.skippedDocs.has(d));
  const unrecognizedFiles = state.files.filter(f => f.status !== 'removed' && f.status === 'unrecognized');

  let html = `<div class="checklist-stats">
    <span class="stat-missing">${missingDocs.length} 缺失</span>
    <span class="stat-divider">|</span>
    <span class="stat-risk">${allDocs.filter(d => !state.confirmedDocs.has(d) && matchedTypeSet.has(d)).length} 待确认</span>
    <span class="stat-divider">|</span>
    <span class="stat-unrec">${unrecognizedFiles.length} 未识别</span>
    <span class="stat-divider">|</span>
    <span class="stat-summary">${confirmedCount} / ${allDocs.length} 项已确认 · 4 类分组</span>
  </div>`;

  html += renderDocGroup('必传单据', expected.base, matchedTypeSet);

  if (expected.optional && expected.optional.length > 0) {
    html += renderOptionalGroup(expected.optional, matchedTypeSet);
  }

  html += renderFreightGroup(expected.fees, matchedTypeSet);
  html += renderTrailerGroup(expected.trailer, matchedTypeSet);
  html += renderTransportGroup(expected.transport, matchedTypeSet);

  const allGroupTypes = new Set([
    ...expected.base, ...(expected.optional || []),
    ...expected.fees, ...expected.trailer, ...expected.transport,
    '货代发票',
  ]);
  const otherFiles = state.files.filter(f =>
    f.status === 'matched' && !f.matchedTypes.some(t => allGroupTypes.has(t))
  );
  if (otherFiles.length > 0) {
    html += `<div class="doc-group">
      <div class="doc-group-header" style="background:var(--bg-elevated);color:var(--text-secondary);">
        <span>其他已识别</span>
        <span class="doc-group-badge" style="background:var(--text-muted);">${otherFiles.length}</span>
      </div>
      <div class="doc-group-body">`;
    for (const f of otherFiles) {
      html += renderFileItem(f, f.matchedTypes[0] || null);
    }
    html += '</div></div>';
  }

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
  const isConfirmed = docType ? state.confirmedDocs.has(docType) : false;
  const isSelected = selectedFileId === file.id;
  const isEditing = editingFileId === file.id;
  const isUuid = isUuidOrHash(file.currentName);

  let statusClass = 'pending';
  let icon = '!';
  if (file.status === 'unrecognized') { statusClass = 'missing'; icon = '⚠'; }
  else if (isConfirmed) { statusClass = 'confirmed'; icon = '✓'; }

  const nameHtml = isEditing
    ? `<input class="doc-rename-input" value="${esc(file.currentName)}" data-file-id="${file.id}" autofocus>`
    : `<span class="doc-name" title="${esc(file.currentName)}">${esc(file.currentName)}</span>`;

  const typeTag = docType ? `<span class="file-tag">${docType}</span>` : '';
  const uuidTag = isUuid ? '<span class="file-tag" style="background:#fef3c7;color:#92400e;">UUID文件</span>' : '';

  let classifyHtml = '';
  if (!docType && file.status === 'unrecognized') {
    const allDocs = state.allDocs;
    const options = allDocs.map(d => `<option value="${esc(d)}">${d}</option>`).join('');
    classifyHtml = `<select class="doc-classify-select" data-file-id="${file.id}" onclick="event.stopPropagation()">
      <option value="">手动分类...</option>
      ${options}
    </select>`;
  }

  return `<div class="doc-item ${statusClass} ${isSelected ? 'selected' : ''}" data-file-id="${file.id}" data-doc-type="${esc(docType || '')}">
    <span class="doc-status-icon ${statusClass}">${icon}</span>
    ${nameHtml}
    ${typeTag}${uuidTag}
    <div class="doc-item-actions">
      ${classifyHtml}
      ${docType ? (isConfirmed
        ? `<button class="doc-btn-confirm confirmed" data-action="unconfirm" data-doc-type="${esc(docType)}">✓ 已确认</button>`
        : `<button class="doc-btn-confirm" data-action="confirm" data-doc-type="${esc(docType)}">确认</button>`)
        : `<button class="doc-btn-confirm missing" data-action="delete" data-file-id="${file.id}">删除</button>`
      }
    </div>
  </div>`;
}

function renderDocGroup(title, docs, matchedTypeSet) {
  const allFiles = state.files.filter(f => f.status !== 'removed');
  const matched = docs.filter(d => matchedTypeSet.has(d));
  const missing = docs.filter(d => !matchedTypeSet.has(d) && !state.skippedDocs.has(d));
  const skipped = docs.filter(d => state.skippedDocs.has(d));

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
    html += `<div class="doc-item missing" data-doc-type="${esc(doc)}">
      <span class="doc-status-icon missing">✕</span>
      <span class="doc-name">${doc}</span>
      <div class="doc-item-actions">
        <button class="doc-btn-confirm missing">缺失</button>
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

function renderOptionalGroup(optionalDocs, matchedTypeSet) {
  const allFiles = state.files.filter(f => f.status !== 'removed');
  const present = optionalDocs.filter(d => matchedTypeSet.has(d));
  const absent = optionalDocs.filter(d => !matchedTypeSet.has(d));

  let html = `<div class="doc-group">
    <div class="doc-group-header" style="background:var(--bg-elevated);color:var(--text-secondary);">
      <span>可选单据</span>
      <span class="doc-group-badge" style="background:var(--text-muted);">${present.length} / ${optionalDocs.length}</span>
    </div>
    <div class="doc-group-body">`;

  for (const doc of present) {
    const files = allFiles.filter(f => f.matchedTypes.includes(doc));
    for (const file of files) {
      html += renderFileItem(file, doc);
    }
  }

  for (const doc of absent) {
    html += `<div class="doc-item" style="opacity:0.5;">
      <span class="doc-status-icon" style="background:var(--border);color:var(--text-muted);">○</span>
      <span class="doc-name" style="color:var(--text-muted);">${doc}</span>
      <span class="doc-action" style="color:var(--text-muted);">可选</span>
    </div>`;
  }

  html += '</div></div>';
  return html;
}

function renderFreightGroup(fees, matchedTypeSet) {
  const priceTerm = state.config.priceTerm;
  const priceDesc = state.priceTermDesc;
  const allFiles = state.files.filter(f => f.status !== 'removed');
  const autoDetected = state.autoPriceTerm;

  let html = `<div class="doc-group">
    <div class="doc-group-header freight">
      <span>货代发票</span>
      <span class="doc-group-config">
        成交方式为
        <select class="doc-config-select" id="sel-price-term" onclick="event.stopPropagation()">
          <option value="EXW" ${priceTerm === 'EXW' ? 'selected' : ''}>EXW</option>
          <option value="FOB" ${priceTerm === 'FOB' ? 'selected' : ''}>FOB</option>
          <option value="C&F" ${priceTerm === 'C&F' ? 'selected' : ''}>C&F</option>
          <option value="CIF" ${priceTerm === 'CIF' ? 'selected' : ''}>CIF</option>
        </select>
        ${autoDetected ? '<span class="auto-badge" title="系统自动识别">自动</span>' : ''}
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
      html += `<div class="doc-item missing" data-doc-type="${esc(fee)}">
        <span class="doc-status-icon missing">✕</span>
        <span class="doc-name">${fee}</span>
        <div class="doc-item-actions">
          <button class="doc-btn-confirm missing">缺失</button>
        </div>
      </div>`;
    }
  }

  // 内容识别为"货代发票"（货代服务费电子发票）的文件归入本组展示
  const freightInvoiceFiles = allFiles.filter(f => f.matchedTypes.includes('货代发票'));
  for (const file of freightInvoiceFiles) {
    html += renderFileItem(file, '货代发票');
  }

  html += '</div></div>';
  return html;
}

function renderTrailerGroup(trailer, matchedTypeSet) {
  const trailerHas = state.config.trailerHas;
  const allFiles = state.files.filter(f => f.status !== 'removed');

  let html = `<div class="doc-group">
    <div class="doc-group-header trailer">
      <span>拖车费</span>
      <span class="doc-group-config">
        <select class="doc-config-select" id="sel-trailer" onclick="event.stopPropagation()">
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
        html += `<div class="doc-item missing" data-doc-type="${esc(doc)}">
          <span class="doc-status-icon missing">✕</span>
          <span class="doc-name">${doc}</span>
          <div class="doc-item-actions">
            <button class="doc-btn-confirm missing">缺失</button>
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
  const transportTerm = state.config.transportTerm;
  const allFiles = state.files.filter(f => f.status !== 'removed');

  let html = `<div class="doc-group">
    <div class="doc-group-header transport">
      <span>运输方式为</span>
      <span class="doc-group-config">
        <select class="doc-config-select" id="sel-transport-term" onclick="event.stopPropagation()">
          <option value="监管仓库" ${transportTerm === '监管仓库' ? 'selected' : ''}>监管仓库</option>
          <option value="其他" ${transportTerm !== '监管仓库' ? 'selected' : ''}>其他</option>
        </select>
      </span>
    </div>
    <div class="doc-group-body">`;

  if (transportTerm === '监管仓库') {
    const importFiles = allFiles.filter(f => f.matchedTypes.includes('保税核注清单'));
    if (importFiles.length > 0) {
      for (const file of importFiles) {
        html += renderFileItem(file, '保税核注清单');
      }
    } else {
      html += `<div class="doc-item missing" data-doc-type="保税核注清单">
        <span class="doc-status-icon missing">✕</span>
        <span class="doc-name">保税核注清单（进口+出口）</span>
        <div class="doc-item-actions">
          <button class="doc-btn-confirm missing">缺失</button>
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

  const file = state.files.find(f => f.id === selectedFileId);
  if (!file || file.status === 'removed') {
    selectedFileId = null;
    empty.style.display = 'flex';
    content.style.display = 'none';
    return;
  }

  empty.style.display = 'none';
  content.style.display = 'flex';

  const docType = (selectedDocType && file.matchedTypes.includes(selectedDocType))
    ? selectedDocType
    : (file.matchedTypes[0] || '未识别');
  document.getElementById('detail-file-name').textContent = file.currentName;
  document.getElementById('detail-file-meta').textContent = file.status === 'matched' ? '已匹配' : '未识别';
  document.getElementById('detail-file-tags').innerHTML = file.matchedTypes.map(t => `<span class="file-tag">${t}</span>`).join('') || '<span class="file-tag" style="background:var(--warning-bg);color:#92400e;">未识别</span>';

  const tipInfo = state.auditTips[docType];
  const auditEl = document.getElementById('detail-audit');
  let auditHtml = '';

  // 货代发票类单据：先展示货代发票总览要点（含成交方式矩阵表），再展示该单据自身要点
  const feeTypes = ['海运费', '空运费', '陆运费', '港杂费', '报关费', '保险费', '国内运输发票'];
  const tipCards = [];
  if (feeTypes.includes(docType) && state.auditTips['货代发票']) {
    tipCards.push({ tip: state.auditTips['货代发票'], title: '货代发票 审核要点' });
  }
  if (tipInfo && (tipInfo.tips?.length > 0 || tipInfo.table)) {
    tipCards.push({ tip: tipInfo, title: `${docType} 审核要点` });
  }

  for (const { tip, title } of tipCards) {
    const cls = tip.severity === 'critical' ? 'tip-critical' : tip.severity === 'warning' ? 'tip-warning' : 'tip-info';
    const icon = tip.severity === 'critical' ? '⚠️' : tip.severity === 'warning' ? '⚡' : '💡';
    let tipBody = '';
    if (tip.tips && tip.tips.length > 0) {
      tipBody += `<ul class="audit-tip-list">${tip.tips.map(t => `<li>${esc(t)}</li>`).join('')}</ul>`;
    }
    if (tip.table && tip.table.header && tip.table.rows) {
      tipBody += `<table class="audit-tip-table"><thead><tr>${tip.table.header.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${tip.table.rows.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    }
    auditHtml += `<div class="audit-tip-card ${cls}">
      <div class="audit-tip-header"><span class="audit-tip-icon">${icon}</span><span class="audit-tip-title">${title}</span></div>
      ${tipBody}
    </div>`;
  }

  const checks = state.validation[String(file.id)];
  if (checks && checks.length > 0) {
    for (const check of checks) {
      const cls = check.severity === 'fail' ? 'tip-critical' : check.severity === 'warning' ? 'tip-warning' : 'tip-info';
      const icon = check.severity === 'fail' ? '✗' : check.severity === 'warning' ? '⚡' : '✓';
      const label = check.severity === 'fail' ? '未通过' : check.severity === 'warning' ? '需确认' : '通过';
      auditHtml += `<div class="audit-tip-card ${cls}">
        <div class="audit-tip-header">
          <span class="audit-tip-icon">${icon}</span>
          <span class="audit-tip-title">${esc(check.check)}</span>
          <span class="validation-badge ${check.severity}">${label}</span>
        </div>
        <p style="font-size:11px;margin:2px 0 0;">${esc(check.detail)}</p>
      </div>`;
    }
  }

  if (!auditHtml) {
    auditHtml = '<div class="audit-tip-empty">该文件类型无需特别审核</div>';
  }
  auditEl.innerHTML = auditHtml;

  const preview = document.getElementById('detail-preview');
  const ext = file.currentName.substring(file.currentName.lastIndexOf('.')).toLowerCase();
  const imageExts = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg'];
  const fileUrl = `/api/file/${state.sessionId}/${file.id}`;

  if (imageExts.includes(ext)) {
    preview.innerHTML = `<img src="${fileUrl}" class="detail-preview-image" onclick="previewFile(${file.id})">`;
  } else if (ext === '.pdf') {
    preview.innerHTML = `<iframe src="${fileUrl}" class="detail-preview-pdf"></iframe>`;
  } else {
    preview.innerHTML = `<div class="detail-preview-placeholder" onclick="previewFile(${file.id})">
      <div class="preview-icon">📄</div><p>${esc(file.currentName)}</p><p class="preview-ext">点击预览</p>
    </div>`;
  }

  const deleteBtn = document.getElementById('btn-detail-delete');
  deleteBtn.style.display = file.status === 'unrecognized' ? '' : 'none';
}

// ================================================================
// 12. Export Button
// ================================================================
function updateExportButton() {
  const confirmedCount = state.confirmedDocs.size;
  document.getElementById('btn-export-nav').disabled = !(confirmedCount > 0 && state.files.length > 0);
}

// ================================================================
// 13. Preview Modal
// ================================================================
function previewFile(fileId) {
  const file = state.files.find(f => f.id === fileId);
  if (!file || !state.sessionId) return;

  const modal = document.getElementById('preview-modal');
  document.getElementById('preview-title').textContent = file.currentName;
  document.getElementById('preview-file-info').textContent = file.currentName;

  const ext = file.currentName.substring(file.currentName.lastIndexOf('.')).toLowerCase();
  const body = document.getElementById('preview-body');
  const fileUrl = `/api/file/${state.sessionId}/${file.id}`;

  if (['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg'].includes(ext)) {
    body.innerHTML = `<img src="${fileUrl}" class="preview-image">`;
  } else if (ext === '.pdf') {
    body.innerHTML = `<iframe src="${fileUrl}" class="preview-pdf"></iframe>`;
  } else {
    body.innerHTML = '<div class="preview-placeholder"><div class="preview-icon">📄</div><p>不支持预览</p></div>';
  }
  modal.classList.add('show');
}

function closePreview() {
  const body = document.getElementById('preview-body');
  body.innerHTML = '';
  document.getElementById('preview-modal').classList.remove('show');
}

// ================================================================
// 14. Utilities
// ================================================================
function esc(s) {
  return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function isUuidOrHash(filename) {
  const name = filename.replace(/\.[^.]+$/, '');
  const uuidRe = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  const hashRe = /^[0-9a-f]{32,}$/i;
  return uuidRe.test(name) || hashRe.test(name);
}

let toastTimer = null;
function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 3000);
}

// ================================================================
// 15. Event Delegation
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
    state.folderName = folderName;
    importFolder(files, folderName);
  });

  dropZone.addEventListener('click', () => supplementInput.click());
  dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('dragover'); });
  dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
  dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    const files = Array.from(e.dataTransfer.files);
    if (files.length) supplementFiles(files);
  });
  supplementInput.addEventListener('change', (e) => {
    const files = Array.from(e.target.files);
    if (files.length) supplementFiles(files);
  });

  document.getElementById('btn-export-nav').addEventListener('click', exportZip);

  document.getElementById('btn-detail-confirm').addEventListener('click', () => {
    if (!selectedFileId) return;
    const file = state.files.find(f => f.id === selectedFileId);
    if (!file || file.matchedTypes.length === 0) return;
    const docType = (selectedDocType && file.matchedTypes.includes(selectedDocType))
      ? selectedDocType
      : file.matchedTypes[0];
    confirmDocType(docType);
  });

  document.getElementById('btn-detail-preview').addEventListener('click', () => {
    if (selectedFileId) previewFile(selectedFileId);
  });

  document.getElementById('btn-detail-delete').addEventListener('click', () => {
    if (selectedFileId) deleteFile(selectedFileId);
  });

  document.getElementById('modal-close-btn').addEventListener('click', closePreview);
  document.getElementById('preview-modal').addEventListener('click', (e) => {
    if (e.target === e.currentTarget) closePreview();
  });

  // Event delegation for dynamic elements
  document.getElementById('master-list').addEventListener('click', (e) => {
    const target = e.target;

    // Confirm button
    const confirmBtn = target.closest('[data-action="confirm"]');
    if (confirmBtn) {
      e.stopPropagation();
      confirmDocType(confirmBtn.dataset.docType);
      return;
    }

    // Unconfirm button
    const unconfirmBtn = target.closest('[data-action="unconfirm"]');
    if (unconfirmBtn) {
      e.stopPropagation();
      unconfirmDocType(unconfirmBtn.dataset.docType);
      return;
    }

    // Delete button
    const deleteBtn = target.closest('[data-action="delete"]');
    if (deleteBtn) {
      e.stopPropagation();
      deleteFile(parseInt(deleteBtn.dataset.fileId));
      return;
    }

    // Select config dropdowns — don't propagate
    if (target.closest('.doc-config-select')) return;

    // Doc item click
    const docItem = target.closest('.doc-item');
    if (docItem) {
      const fileId = docItem.dataset.fileId;
      const docType = docItem.dataset.docType;
      if (fileId) {
        selectedFileId = parseInt(fileId);
        selectedDocType = docType || `file_${fileId}`;
      } else if (docType) {
        selectedDocType = docType;
        selectedFileId = null;
        const files = state.files.filter(f => f.status !== 'removed' && f.matchedTypes.includes(docType));
        if (files.length > 0) selectedFileId = files[0].id;
      }
      renderAll();
    }
  });

  // Double-click to rename
  document.getElementById('master-list').addEventListener('dblclick', (e) => {
    const docItem = e.target.closest('.doc-item');
    if (docItem && docItem.dataset.fileId) {
      editingFileId = parseInt(docItem.dataset.fileId);
      renderAll();
      setTimeout(() => {
        const input = document.querySelector('.doc-rename-input');
        if (input) { input.focus(); input.select(); }
      }, 10);
    }
  });

  // Rename input events
  document.getElementById('master-list').addEventListener('blur', (e) => {
    if (e.target.classList.contains('doc-rename-input')) {
      const fileId = parseInt(e.target.dataset.fileId);
      finishRename(fileId, e.target.value);
    }
  }, true);

  document.getElementById('master-list').addEventListener('keydown', (e) => {
    if (e.target.classList.contains('doc-rename-input')) {
      if (e.key === 'Enter') e.target.blur();
      if (e.key === 'Escape') { cancelRename(); }
    }
  });

  // Manual classify dropdown
  document.getElementById('master-list').addEventListener('change', (e) => {
    if (e.target.classList.contains('doc-classify-select')) {
      const fileId = parseInt(e.target.dataset.fileId);
      manualClassify(fileId, e.target.value);
    }
  });

  // Config select changes
  document.getElementById('master-list').addEventListener('change', (e) => {
    if (e.target.id === 'sel-price-term') {
      updateConfig('priceTerm', e.target.value);
    } else if (e.target.id === 'sel-trailer') {
      updateConfig('trailerHas', e.target.value === 'true');
    } else if (e.target.id === 'sel-transport-term') {
      updateConfig('transportTerm', e.target.value);
    }
  });

  // Keyboard shortcuts
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (editingFileId) cancelRename();
      else closePreview();
    }
  });
});
