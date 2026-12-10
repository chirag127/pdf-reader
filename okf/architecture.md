---
type: Architecture
description: How the pdf-reader helper isolates downloads and extraction and what it writes.
tags: [pdf, docling, architecture]
generated: { by: claude-code, at: 2026-12-10 }
sources:
  - id: helper
    resource: scripts/read_pdf.py
    title: Extraction helper
  - id: skill
    resource: SKILL.md
    title: Skill instructions
---

The skill is one Markdown file (`SKILL.md`) and one Python helper
(`scripts/read_pdf.py`)[^helper].

## Process layout

- The helper refuses to run unless Python is started with `-I`, then sets
  its working directory to the trusted `scripts` folder.
- A public HTTPS URL is downloaded by a separate `--download-worker`
  process into a new `download-*` folder. It checks that every address,
  including redirects, is public, allows only port 443, sends no
  credentials and stops at 50 MiB. The parent kills the worker after
  120 s and removes the partial folder.
- Extraction runs in a separate `--worker` process with a 600 s timeout.
  Its output goes to `process.log` in a new `extract-*` folder.

## Modes

- `text`: pypdfium2 embedded text and page PNGs. No model downloads.
- `structured`: Docling layout and table structure, OCR off.
- `ocr`: Docling with RapidOCR on ONNX Runtime, full page, one language.

Docling runs on CPU with remote services and external plugins disabled.

## Output

Each run writes `extraction.json`, `extraction.txt`, `page-NNNN.png`,
`table-NNN.csv` (structured and ocr), `source.json` and `process.log`.
`extraction.json` holds the SHA-256 of the source, page range and
`untrusted_content: true`. Files are opened with exclusive create, so
earlier output is never overwritten.

## Limits

1 to 20 pages per run, 100,000 characters per page, 1,000,000 per table
CSV, 50 MiB input[^skill].

[^helper]: `scripts/read_pdf.py`
[^skill]: `SKILL.md`, section "Run"
