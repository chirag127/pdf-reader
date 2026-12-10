---
type: Reference
description: Run, smoke, syntax and lint commands for the pdf-reader skill, checked 2026-12-10.
tags: [pdf, commands]
generated: { by: claude-code, at: 2026-12-10 }
sources:
  - id: skill
    resource: SKILL.md
    title: Skill instructions
---

The repo has no package file, build, in-repo tests or CI.

## Environment

Docling 2.156.0 installed as a uv tool with Python 3.11[^skill]:

```powershell
uv tool install --python 3.11 --with onnxruntime 'docling==2.156.0'
$py = "$env:APPDATA/uv/tools/docling/Scripts/python.exe"
```

## Checks (run 2026-12-10)

- `& $py -I scripts/read_pdf.py --help` prints the usage line. Pass.
- `python -I -m py_compile scripts/read_pdf.py` exits 0. Pass.
- `evals/evals.json` parses as JSON. Pass.
- `ruff check scripts/read_pdf.py` reports 2 `I001` import-order findings
  (top-level imports and the Docling imports in `extract`). Known, not
  fixed.

## Tests outside the repo

`SKILL.md` names regression tools in a sibling `pdf-reader-workspace`
directory: `python -I -m unittest discover -s '<workspace>' -p 'test_*.py'`
and `python -I '<workspace>/verify_smoke.py'`. They are not tracked here.

[^skill]: `SKILL.md`, sections "Run" and "Installation, models, and limitations"
