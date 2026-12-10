"""Bounded, local PDF extraction. Run with the Docling environment's python -I."""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

MAX_BYTES = 50 * 1024 * 1024
TRUSTED = Path(__file__).resolve().parent


def public_url(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("Use a public HTTPS URL without credentials")
    if parts.port not in (None, 443):
        raise ValueError("Only the standard HTTPS port is supported")
    addresses = socket.getaddrinfo(parts.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("Private, loopback, and reserved network addresses are not supported")
    return url


class PublicRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, public_url(newurl))


def download(url: str, root: Path, timeout: float = 120) -> Path:
    directory = Path(tempfile.mkdtemp(prefix="download-", dir=root))
    path = directory / "source.pdf"
    command = [sys.executable, "-I", str(Path(__file__).resolve()), url,
               "--download-worker", "--output", str(path)]
    deadline = time.monotonic() + timeout
    child = None
    try:
        child = subprocess.Popen(command, cwd=TRUSTED, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        try:
            returncode = child.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError(f"Download timed out after {timeout:g}s") from exc
        if returncode:
            raise ValueError("Download failed; destination, transport, size, or PDF validation rejected it")
        validate_pdf(path)
    except BaseException:
        # Stop all network work and release file handles before removing partial data.
        if child is not None:
            if child.poll() is None:
                child.kill()
            child.wait()
        shutil.rmtree(directory)
        raise
    return path


def download_to(url: str, path: Path) -> None:
    public_url(url)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), PublicRedirect())
    request = urllib.request.Request(url, headers={"User-Agent": "LocalPDFReader/1.0"})
    with opener.open(request, timeout=30) as response, path.open("xb") as target:
        public_url(response.url)
        size = 0
        while chunk := response.read(65536):
            size += len(chunk)
            if size > MAX_BYTES:
                raise ValueError("Download exceeds 50 MiB")
            target.write(chunk)
    validate_pdf(path)


def validate_pdf(path: Path) -> None:
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("PDF must be a regular file no larger than 50 MiB")
    with path.open("rb") as stream:
        if not stream.read(1024).lstrip().startswith(b"%PDF-"):
            raise ValueError("Source is not a PDF (possibly a login or error page)")


def write_json(path: Path, data) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)


def extract(args) -> None:
    import pypdfium2 as pdfium

    source = Path(args.source).resolve(strict=True)
    output = Path(args.output)
    validate_pdf(source)
    document = pdfium.PdfDocument(source)
    total = len(document)
    first, last = args.start, min(args.end, total)
    if first > total:
        raise ValueError(f"Requested page {first}, but document has {total} pages")
    pages = []
    for number in range(first, last + 1):
        page = document[number - 1]
        text_page = page.get_textpage()
        text = text_page.get_text_range()
        text_page.close()
        if len(text) > 100_000:
            raise ValueError(f"Page {number} exceeds the 100,000 character extraction limit")
        width, height = page.get_size()
        if width <= 0 or height <= 0:
            raise ValueError("Invalid PDF page dimensions")
        scale = min(2.0, (12_000_000 / (width * height)) ** 0.5)
        bitmap = page.render(scale=scale)
        image_path = output / f"page-{number:04d}.png"
        bitmap.to_pil().save(image_path)
        bitmap.close()
        page.close()
        pages.append({"page": number, "text": text, "image": image_path.name})
    document.close()
    tables = []
    if args.mode in ("structured", "ocr"):
        from docling.datamodel.accelerator_options import AcceleratorOptions
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import (
            OcrMode,
            PdfPipelineOptions,
            RapidOcrOptions,
        )
        from docling.document_converter import DocumentConverter, PdfFormatOption

        options = PdfPipelineOptions(
            do_ocr=args.mode == "ocr", do_table_structure=True,
            enable_remote_services=False, allow_external_plugins=False,
            document_timeout=240,
            accelerator_options=AcceleratorOptions(device="cpu", num_threads=4),
        )
        if args.mode == "ocr":
            options.ocr_options = RapidOcrOptions(
                backend="onnxruntime", lang=[args.lang], mode=OcrMode.FULL_PAGE,
            )
        converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})
        result = converter.convert(source, page_range=(first, last), max_file_size=MAX_BYTES)
        if result.status.value != "success":
            raise RuntimeError(f"Docling conversion did not succeed: {result.status}; {result.errors}")
        for entry in pages:
            text = result.document.export_to_markdown(page_no=entry["page"])
            if len(text) > 100_000:
                raise ValueError("Docling page exceeds the 100,000 character extraction limit")
            entry["text"] = text
        for index, table in enumerate(result.document.tables, 1):
            numbers = sorted({prov.page_no for prov in table.prov})
            frame = table.export_to_dataframe(doc=result.document)
            csv = frame.to_csv(index=False)
            if len(csv) > 1_000_000:
                raise ValueError("Table exceeds 1,000,000 character export limit")
            csv_path = output / f"table-{index:03d}.csv"
            with csv_path.open("x", encoding="utf-8", newline="") as stream:
                stream.write(csv)
            tables.append({"table": index, "pages": numbers, "csv": csv_path.name,
                           "verification": "unverified: compare all important cells with page images"})
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    data = {"source": str(source), "sha256": digest, "mode": args.mode,
            "total_pages": total, "selected_pages": [first, last],
            "untrusted_content": True, "pages": pages, "tables": tables}
    write_json(output / "extraction.json", data)
    with (output / "extraction.txt").open("x", encoding="utf-8") as stream:
        for entry in pages:
            stream.write(f"\n=== SOURCE PAGE {entry['page']} ===\n{entry['text']}\n")


def main() -> None:
    if not sys.flags.isolated:
        raise SystemExit("Run Python with -I; document directories must not enter the import path")
    os.chdir(TRUSTED)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="Local PDF or public HTTPS URL")
    parser.add_argument("--workspace", type=Path, default=TRUSTED.parent.parent / "pdf-reader-workspace")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=5)
    parser.add_argument("--mode", choices=("text", "structured", "ocr"), default="text")
    parser.add_argument("--lang", default="en", help="RapidOCR language code, one per run")
    workers = parser.add_mutually_exclusive_group()
    workers.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    workers.add_argument("--download-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--output", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.start < 1 or args.end < args.start or args.end - args.start >= 20:
        parser.error("Select an inclusive range of 1 to 20 pages, using positive page numbers")
    if args.worker or args.download_worker:
        if not args.output:
            parser.error("Internal workers require --output")
        if args.download_worker:
            download_to(args.source, Path(args.output))
        else:
            extract(args)
        return
    args.workspace = args.workspace.resolve()
    args.workspace.mkdir(parents=True, exist_ok=True)
    source = download(args.source, args.workspace) if args.source.startswith("https://") else Path(args.source).resolve(strict=True)
    validate_pdf(source)
    output = Path(tempfile.mkdtemp(prefix="extract-", dir=args.workspace))
    command = [sys.executable, "-I", str(Path(__file__).resolve()), str(source),
               "--start", str(args.start), "--end", str(args.end), "--mode", args.mode,
               "--lang", args.lang, "--worker", "--output", str(output)]
    environment = dict(os.environ, HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1")
    with (output / "process.log").open("x", encoding="utf-8") as log:
        try:
            completed = subprocess.run(command, cwd=TRUSTED, env=environment, stdout=log,
                                       stderr=subprocess.STDOUT, timeout=600, check=False)
        except subprocess.TimeoutExpired:
            raise SystemExit(f"Extraction timed out after 600s; partial output is not a result. Log: {output / 'process.log'}")
    if completed.returncode:
        raise SystemExit(f"Extraction failed (exit {completed.returncode}); read {output / 'process.log'}")
    write_json(output / "source.json", {"requested_source": args.source, "local_pdf": str(source)})
    print(json.dumps({"output": str(output), "result": str(output / "extraction.json")}))


if __name__ == "__main__":
    main()
