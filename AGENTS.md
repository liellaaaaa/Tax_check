# AGENTS.md

## Project overview

退税资料智能审核助手 — a tax-refund document audit tool for 宏昊化工 (Honghao Chemical). The system scans imported folders of scanned/photographed export documents (PDFs, images, Excel, Word), classifies them into required document categories, and performs completeness + consistency checks.

**Status**: Early stage. PRD exists; a single-file HTML/CSS/JS prototype is under `workspace/`. No backend, no package manager, no tests.

## Key files

- `退税资料智能审核助手需求文档（PRD）.md` — Product requirements document (Chinese). Source of truth for all business rules.
- `workspace/tax-refund-audit-prototype/index.html` — High-fidelity HTML prototype (v0.9, ~1000 lines). Single-file with Tailwind CDN. This is the UI reference.
- `workspace/tax-refund-audit-prototype/detect.html` — **文件检测工具 v1.0** (~250 lines HTML). 实际可运行的文件名匹配检测工具，支持文件夹导入、关键词匹配、zip导出。
- `workspace/tax-refund-audit-prototype/style.css` — CSS 样式文件（设计系统，基于 frontendassest 风格）。
- `workspace/tax-refund-audit-prototype/app.js` — JavaScript 逻辑文件（匹配规则、工作集管理、zip导出）。
- `workspace/index.html` — Copy of the prototype (identical to above).
- `workspace/generate_prd.py` — Script that generates the PRD as a .docx file (requires `python-docx`).
- `workspace/read_docx.py` — Utility to dump .docx text/tables to UTF-8 (requires `python-docx`).
- `workspace/inspect_excel.py` — Utility to inspect .xlsx structure (requires `openpyxl`).
- `workspace/fix_merges.py`, `fix_merges_v2.py` — One-off Excel merge-cell repair scripts.
- `3-4 WA305 HT250221A02 USD10800 退税资料/` — Sample data: one batch of tax-refund documents with an .xlsx file and a subfolder of scanned docs.
- `图片和附件/` — Screenshots referenced by the PRD.

## Architecture

- **No build system, no package.json, no requirements.txt.** The prototype is a self-contained HTML file loaded via `file://` or local server.
- The prototype uses Tailwind CSS (CDN) and vanilla JavaScript — no framework.
- `detect.html` additionally uses JSZip (CDN) and FileSaver.js (CDN) for zip export.
- `detect.html` is split into three files: `detect.html` (structure), `style.css` (design system), `app.js` (logic).
- Python scripts in `workspace/` are standalone utilities (not part of a running app).
- Data lives in local folders named by batch convention: `WA<code> HT<code> USD<amount> 退税资料`.

## detect.html - 文件检测工具

### 运行方式
浏览器直接打开 `workspace/tax-refund-audit-prototype/detect.html`。

### 核心功能
1. **导入文件夹**：用户选择退税文件夹，系统读取所有文件
2. **关键词匹配**：按优先级匹配文件名（货代子项 > 特定单据 > 通用关键词）
3. **检测结果**：三色面板（已匹配/缺失/未识别）
4. **补充文件**：拖拽补充文件到工作集，自动重新匹配
5. **配置切换**：成交方式/运输方式/拖车费联动
6. **导出 zip**：将已确认文件打包为 zip 下载

### 匹配优先级
- P1: 货代发票子项（海运费、港杂费、保险费、报关费、国内运输发票）
- P2: 特定单据全称（报关底单、出口发票、出口退税联...）
- P3: 通用关键词（发票、合同、PI...）— 仅 fallback

### 一文多挂
文件名含顿号"、"时，拆分后逐段独立匹配。如 `合同、装箱单、发票、代理报关委托书.pdf` 匹配 4 个类型。

## Conventions

- **Batch number format**: folder name split by spaces, first 3 fields = batch ID (e.g., `WA305 HT250221A02 USD10800`).
- **Document classification**: 16 required document types + conditional documents triggered by trade terms (CIF/FOB/C&F/EXW), trailer fees, and warehouse type. See PRD §F3 for the full matrix.
- **Language**: All user-facing text and PRD content is in Chinese (Simplified).
- **File naming**: Sample folders follow the pattern `<batch-id> 退税资料`. Files inside may have informal names that need keyword-based matching to document categories.

## Development notes

- The prototype is the current "working artifact" — iterate on it to explore UI interactions before building the real system.
- `detect.html` is the first functional tool — use it to validate matching rules with real data.
- The PRD marks P1 (field-level OCR validation) and P2 (cross-document consistency) as deferred — they require an LLM/OCR backend not yet chosen.
- Model selection (Qwen2.5-VL-72B, GPT-4o, InternVL2, etc.) is listed as "待确认" in the PRD — no decision made yet.
- All data processing must be local (security requirement: no public cloud upload).
