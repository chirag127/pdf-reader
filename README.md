# pdf-reader

An agent skill that reads PDF files on Windows. It reads local PDFs or
public HTTPS PDF links. It gives page citations, pulls out tables and runs
OCR on scanned pages. Everything runs on your own machine with a local
Docling install. No API key or upload service is used.

## What is in the repo

- `SKILL.md`: the skill that the agent follows.
- `scripts/read_pdf.py`: the extraction helper. Run it with `python -I`.
- `evals/evals.json`: three skill evals.
- `okf/`: notes on how the skill works. Start at `okf/index.md`.

## Install

1. Install Docling as a uv tool:

   ```powershell
   uv tool install --python 3.11 --with onnxruntime "docling==2.156.0"
   ```

2. Clone this repo into your agent skills folder, for example
   `~/.agents/skills/pdf-reader`.

## Use

```powershell
$py = "$env:APPDATA/uv/tools/docling/Scripts/python.exe"
$ws = "$env:LOCALAPPDATA/opencode/pdf-reader-workspace"
& $py -I scripts/read_pdf.py "C:/absolute/report.pdf" `
  --workspace $ws --start 1 --end 5 --mode text
```

Modes:

- `text`: fast embedded text and page images. Start here.
- `structured`: Docling layout and tables, no OCR.
- `ocr`: local OCR for scanned pages.

Each run reads 1 to 20 pages. The helper prints the path of
`extraction.json`. See `SKILL.md` for the full rules.

## Checks

- `python -I -m py_compile scripts/read_pdf.py` exits 0.
- `& $py -I scripts/read_pdf.py --help` prints the usage line.

## License

MIT. See `LICENSE`.
