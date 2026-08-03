"""
退税资料文件检测工具 — FastAPI 入口
"""
import os
import sys
import uuid
import shutil
import tempfile
import webbrowser
import threading
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from detector.rules import DOC_AUDIT_TIPS, PRICE_TERM_MAP, PRICE_TERM_DESC
from detector.matcher import match_filename, parse_batch_no, is_uuid_or_hash
from detector.classifier import (
    run_detection, build_expected_docs, auto_detect_price_term,
    auto_classify_and_rename, ocr_classify_unrecognized,
)
from detector.validator import validate_all_files
from detector.highlighter import highlight_pdf_with_checks

# ================================================================
# 会话存储（单用户桌面应用，内存即可）
# ================================================================
sessions: dict[str, dict] = {}

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    for sid, sess in sessions.items():
        tmp = sess.get('tmp_dir')
        if tmp and os.path.isdir(tmp):
            shutil.rmtree(tmp, ignore_errors=True)


app = FastAPI(title='退税资料检测工具', lifespan=lifespan)
app.mount('/static', StaticFiles(directory=str(BASE_DIR / 'static')), name='static')
templates = Jinja2Templates(directory=str(BASE_DIR / 'templates'))


# ================================================================
# 页面
# ================================================================
@app.get('/', response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse('index.html', {'request': request})


# ================================================================
# API: 导入文件夹
# ================================================================
@app.post('/api/import')
async def import_folder(
    files: list[UploadFile] = File(...),
    folder_name: str = '',
):
    if not files:
        raise HTTPException(400, '没有文件')

    session_id = str(uuid.uuid4())[:8]
    tmp_dir = tempfile.mkdtemp(prefix='tax_check_')

    file_records = []
    all_paths = []
    fid = 0

    exclude_files = ['thumbs.db', '.ds_store', 'desktop.ini']
    exclude_exts = ['.xlsx']

    for uf in files:
        raw_name = uf.filename or ''
        name = raw_name.split('/')[-1].split('\\')[-1]
        ext = Path(name).suffix.lower()

        if not ext:
            continue
        if name.lower() in exclude_files:
            continue
        if ext in exclude_exts:
            dest = os.path.join(tmp_dir, f'__raw_{name}')
            with open(dest, 'wb') as f:
                content = await uf.read()
                f.write(content)
            all_paths.append(dest)
            continue

        dest = os.path.join(tmp_dir, name)
        with open(dest, 'wb') as f:
            content = await uf.read()
            f.write(content)

        fid += 1
        file_records.append({
            'id': fid,
            'originalName': name,
            'currentName': name,
            'path': dest,
            'matchedTypes': [],
            'status': 'pending',
        })
        all_paths.append(dest)

    display_name = folder_name or '未命名'
    batch_no = parse_batch_no(display_name)

    config = {'priceTerm': 'CIF', 'transportTerm': '监管仓库', 'trailerHas': True}

    auto_term = auto_detect_price_term(all_paths)
    auto_detected = False
    if auto_term:
        config['priceTerm'] = auto_term
        auto_detected = True

    renamed_count = auto_classify_and_rename(file_records)

    result = run_detection(file_records, config)

    ocr_classify_unrecognized(file_records)
    result = run_detection(file_records, config)

    sessions[session_id] = {
        'batchNo': batch_no,
        'folderName': display_name,
        'config': config,
        'files': file_records,
        'confirmedDocs': set(),
        'skippedDocs': set(),
        'autoPriceTerm': auto_detected,
        'tmp_dir': tmp_dir,
        'fileIdCounter': fid,
    }

    return _build_response(session_id, result, renamed_count, auto_detected, auto_term)


def _build_response(session_id, result, renamed_count=0, auto_detected=False, auto_term=None, skip_validation=False):
    sess = sessions[session_id]
    files_data = []
    for f in sess['files']:
        if f['status'] == 'removed':
            continue
        files_data.append({
            'id': f['id'],
            'originalName': f['originalName'],
            'currentName': f['currentName'],
            'matchedTypes': f['matchedTypes'],
            'status': f['status'],
        })

    confirmed = list(sess['confirmedDocs'])
    skipped = list(sess['skippedDocs'])

    if not skip_validation:
        validation = validate_all_files(sess['files'], sess['config'])
        sess['validation'] = validation
    validation_data = {}
    for fid, checks in sess.get('validation', {}).items():
        validation_data[str(fid)] = checks

    return {
        'sessionId': session_id,
        'batchNo': sess['batchNo'],
        'config': sess['config'],
        'autoPriceTerm': sess['autoPriceTerm'],
        'files': files_data,
        'confirmedDocs': confirmed,
        'skippedDocs': skipped,
        'expected': result['expected'],
        'allDocs': result['allDocs'],
        'optionalDocs': result.get('optionalDocs', []),
        'matchedTypeSet': result['matchedTypeSet'],
        'missingDocs': result['missingDocs'],
        'priceTermDesc': result['priceTermDesc'],
        'auditTips': DOC_AUDIT_TIPS,
        'renamedCount': renamed_count,
        'validation': validation_data,
    }


# ================================================================
# API: 补充文件
# ================================================================
@app.post('/api/supplement/{session_id}')
async def supplement_files(session_id: str, files: list[UploadFile] = File(...)):
    sess = sessions.get(session_id)
    if not sess:
        raise HTTPException(404, '会话不存在')

    fid = sess['fileIdCounter']
    exclude_files = ['thumbs.db', '.ds_store', 'desktop.ini']
    exclude_exts = ['.xlsx']

    for uf in files:
        name = (uf.filename or '').split('/')[-1].split('\\')[-1]
        ext = Path(name).suffix.lower()
        if not ext or name.lower() in exclude_files or ext in exclude_exts:
            continue

        dest = os.path.join(sess['tmp_dir'], name)
        with open(dest, 'wb') as f:
            content = await uf.read()
            f.write(content)

        fid += 1
        sess['files'].append({
            'id': fid,
            'originalName': name,
            'currentName': name,
            'path': dest,
            'matchedTypes': [],
            'status': 'pending',
        })

    sess['fileIdCounter'] = fid
    ocr_classify_unrecognized(sess['files'])
    result = run_detection(sess['files'], sess['config'])
    return _build_response(session_id, result)


# ================================================================
# API: 更新配置
# ================================================================
@app.post('/api/config/{session_id}')
async def update_config(session_id: str, request: Request):
    sess = sessions.get(session_id)
    if not sess:
        raise HTTPException(404, '会话不存在')

    body = await request.json()
    for key in ('priceTerm', 'transportTerm', 'trailerHas'):
        if key in body:
            sess['config'][key] = body[key]

    sess['skippedDocs'] = set()
    result = run_detection(sess['files'], sess['config'])
    return _build_response(session_id, result)


# ================================================================
# API: 确认/取消确认
# ================================================================
@app.post('/api/confirm/{session_id}')
async def confirm_doc(session_id: str, body: dict):
    sess = sessions.get(session_id)
    if not sess:
        raise HTTPException(404, '会话不存在')
    doc_type = body.get('docType', '')
    sess['confirmedDocs'].add(doc_type)
    result = run_detection(sess['files'], sess['config'])
    return _build_response(session_id, result, skip_validation=True)


@app.post('/api/unconfirm/{session_id}')
async def unconfirm_doc(session_id: str, body: dict):
    sess = sessions.get(session_id)
    if not sess:
        raise HTTPException(404, '会话不存在')
    doc_type = body.get('docType', '')
    sess['confirmedDocs'].discard(doc_type)
    result = run_detection(sess['files'], sess['config'])
    return _build_response(session_id, result, skip_validation=True)


# ================================================================
# API: 重命名
# ================================================================
@app.post('/api/rename/{session_id}/{file_id}')
async def rename_file(session_id: str, file_id: int, request: Request):
    sess = sessions.get(session_id)
    if not sess:
        raise HTTPException(404, '会话不存在')

    body = await request.json()
    new_name = body.get('newName', '').strip()
    if not new_name:
        raise HTTPException(400, '文件名不能为空')

    f = next((f for f in sess['files'] if f['id'] == file_id), None)
    if not f:
        raise HTTPException(404, '文件不存在')

    old_path = f['path']
    new_path = os.path.join(sess['tmp_dir'], new_name)

    if old_path != new_path and os.path.exists(old_path):
        os.rename(old_path, new_path)
        f['path'] = new_path

    f['currentName'] = new_name
    result = run_detection(sess['files'], sess['config'])
    return _build_response(session_id, result)


# ================================================================
# API: 手动分类
# ================================================================
@app.post('/api/classify/{session_id}/{file_id}')
async def classify_file(session_id: str, file_id: int, request: Request):
    sess = sessions.get(session_id)
    if not sess:
        raise HTTPException(404, '会话不存在')

    body = await request.json()
    doc_type = body.get('docType', '')
    if not doc_type:
        raise HTTPException(400, '文档类型不能为空')

    f = next((f for f in sess['files'] if f['id'] == file_id), None)
    if not f:
        raise HTTPException(404, '文件不存在')

    f['manualTypes'] = [doc_type]
    result = run_detection(sess['files'], sess['config'])
    return _build_response(session_id, result)


# ================================================================
# API: 删除文件
# ================================================================
@app.delete('/api/file/{session_id}/{file_id}')
async def delete_file(session_id: str, file_id: int):
    sess = sessions.get(session_id)
    if not sess:
        raise HTTPException(404, '会话不存在')

    f = next((f for f in sess['files'] if f['id'] == file_id), None)
    if not f:
        raise HTTPException(404, '文件不存在')

    f['status'] = 'removed'
    result = run_detection(sess['files'], sess['config'])
    return _build_response(session_id, result)


# ================================================================
# API: 文件预览
# ================================================================
def _xls_to_html(file_path: str) -> str:
    """将 .xls 文件转为 HTML 表格"""
    import xlrd
    try:
        wb = xlrd.open_workbook(file_path, encoding_override='utf-8')
    except Exception:
        wb = xlrd.open_workbook(file_path)
    parts = ['<html><head><meta charset="utf-8"><style>',
             'body{font-family:sans-serif;font-size:13px;padding:12px}',
             'table{border-collapse:collapse;width:100%}',
             'td,th{border:1px solid #ccc;padding:4px 8px;text-align:left;white-space:pre-wrap}',
             'tr:nth-child(even){background:#f7f7f7}',
             'h3{margin:16px 0 6px}',
             '</style></head><body>']
    for ws in wb.sheets():
        name = ws.name
        try:
            name = name.encode('latin-1').decode('gbk')
        except (UnicodeDecodeError, UnicodeEncodeError):
            pass
        parts.append(f'<h3>{name}</h3><table>')
        for rx in range(min(ws.nrows, 200)):
            parts.append('<tr>')
            for cx in range(ws.ncols):
                val = ws.cell_value(rx, cx)
                if isinstance(val, float) and val == int(val):
                    val = int(val)
                parts.append(f'<td>{val}</td>')
            parts.append('</tr>')
        parts.append('</table>')
    parts.append('</body></html>')
    return ''.join(parts)


@app.get('/api/file/{session_id}/{file_id}')
async def get_file(session_id: str, file_id: int):
    sess = sessions.get(session_id)
    if not sess:
        raise HTTPException(404, '会话不存在')

    f = next((f for f in sess['files'] if f['id'] == file_id), None)
    if not f or f['status'] == 'removed':
        raise HTTPException(404, '文件不存在')

    ext = Path(f['currentName']).suffix.lower()

    if ext == '.xls':
        try:
            html = _xls_to_html(f['path'])
            return HTMLResponse(html)
        except Exception:
            raise HTTPException(500, '无法读取该 .xls 文件')

    media_types = {
        '.pdf': 'application/pdf',
        '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
        '.png': 'image/png', '.gif': 'image/gif',
        '.bmp': 'image/bmp', '.webp': 'image/webp', '.svg': 'image/svg+xml',
    }
    media_type = media_types.get(ext, 'application/octet-stream')

    serve_path = f['path']

    if ext == '.pdf':
        validation = sess.get('validation', {})
        checks = validation.get(file_id, [])
        has_matches = any(c.get('matches') for c in checks)

        if has_matches:
            cache_key = f'highlight_{file_id}'
            cached = sess.get(cache_key)
            if cached and os.path.exists(cached):
                serve_path = cached
            else:
                highlighted = highlight_pdf_with_checks(f['path'], checks)
                if highlighted:
                    sess[cache_key] = highlighted
                    serve_path = highlighted

    return FileResponse(
        serve_path,
        media_type=media_type,
        filename=f['currentName'],
        content_disposition_type='inline',
    )


# ================================================================
# API: 导出 zip
# ================================================================
@app.post('/api/export/{session_id}')
async def export_zip(session_id: str):
    sess = sessions.get(session_id)
    if not sess:
        raise HTTPException(404, '会话不存在')

    import zipfile
    import io

    zip_buffer = io.BytesIO()
    exported = set()
    name_counter = {}

    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in sess['files']:
            if f['status'] == 'removed':
                continue
            has_confirmed = any(t in sess['confirmedDocs'] for t in f['matchedTypes'])
            if not has_confirmed:
                continue
            key = f'{os.path.getsize(f["path"])}_{f["originalName"]}'
            if key in exported:
                continue
            exported.add(key)

            suffix = Path(f['currentName']).suffix
            doc_type = f['matchedTypes'][0] if f['matchedTypes'] else None
            if doc_type:
                base_name = doc_type
                count = name_counter.get(base_name, 0) + 1
                name_counter[base_name] = count
                arc_name = f'{base_name}{suffix}' if count == 1 else f'{base_name}({count}){suffix}'
            else:
                arc_name = f['currentName']
            zf.write(f['path'], arc_name)

    zip_buffer.seek(0)
    zip_path = os.path.join(sess['tmp_dir'], f'{sess["folderName"]}.zip')
    with open(zip_path, 'wb') as out:
        out.write(zip_buffer.read())

    return FileResponse(
        zip_path,
        media_type='application/zip',
        filename=f'{sess["folderName"]}.zip',
    )


# ================================================================
# 启动
# ================================================================
def open_browser():
    import time
    time.sleep(1.5)
    webbrowser.open('http://localhost:8000')


if __name__ == '__main__':
    threading.Thread(target=open_browser, daemon=True).start()
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8000, log_level='info')
