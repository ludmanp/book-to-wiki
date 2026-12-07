# /// script
# requires-python = ">=3.10"
# dependencies = ["Pillow>=10"]
# ///
"""Extract a scanned PDF (page images, no text layer) into raw markdown via Apple Vision OCR
(macOS), one `## p<N>` heading per page. Lines are rebuilt from OCR boxes in pdftotext -layout
style, so table columns keep their horizontal position.

Usage:
  uv run scripts/extract_ocr_pdf.py <pdf> <slug> "<title>" [options]
Options:
  --page-offset K     anchor = printed page = PDF page + K; pages before printed page 1 get `#pdf<N>`
  --pages A-B,C       only these PDF pages (always try a sample of 10-20 pages first)
  --langs L1,L2       Vision languages (default ru-RU,en-US). Vision has no Latvian: use
                      cs-CZ,pl-PL,en-US with --no-correct; macrons are still often lost
  --no-correct        turn off Vision language correction (non-supported languages, codes, numbers)
  --rotate PAGES:DEG  rotate these PDF pages clockwise before OCR, e.g. 5-8:270 (repeatable)
  --dpi 200           render resolution (300 for small print and tables)
  --columns 2         read two-column pages column by column; pages without a gutter keep the layout
  --chunk 20          pages rendered and recognised per batch; each page's OCR is cached, so an
                      interrupted run continues where it stopped (same options, same cache)
  --cache DIR         cache folder (default ~/Library/Caches/book-to-wiki/<slug>-<hash>)
  --vault wiki | --raw-dir DIR | --root DIR   where raw/ is (default <git top>/wiki/raw)
Output: <raw>/<slug>/<slug>.md, quality summary on stdout. OCR of tables is lossy: numbers that go
into data files are transcribed from the page image (pdftoppm -r 150 -f N -l N), OCR only checks.
Timing: about 1-2 s per page for rendering and OCR at 200 dpi; run long books in the background.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import add_output_args, anchor, offset_check, out_dir, parse_pages, quality_lines, rel_source, write_raw  # noqa: E402
from _ocr import CACHE_ROOT, build_ocr, low_conf_share, ocr_env, page_lines, page_numbers, run_ocr  # noqa: E402


def pdf_pages(pdf: Path) -> int:
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True).stdout
    return int(next(l.split()[-1] for l in info.splitlines() if l.startswith("Pages:")))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("slug")
    ap.add_argument("title")
    ap.add_argument("--page-offset", type=int, default=0)
    ap.add_argument("--pages")
    ap.add_argument("--langs", default="ru-RU,en-US")
    ap.add_argument("--no-correct", action="store_true")
    ap.add_argument("--rotate", action="append", default=[])
    ap.add_argument("--dpi", default="200")
    ap.add_argument("--columns", choices=["2"])
    ap.add_argument("--chunk", type=int, default=20)
    ap.add_argument("--cache")
    add_output_args(ap)
    args = ap.parse_args()

    pdf = Path(args.pdf)
    root, out = out_dir(args, args.slug)
    n = pdf_pages(pdf)
    pages = parse_pages(args.pages, n)
    rotate = {}
    for spec in args.rotate:
        rng, deg = spec.split(":")
        rotate.update({p: int(deg) for p in parse_pages(rng, n)})

    st = pdf.stat()
    key = json.dumps([str(pdf.resolve()), st.st_size, int(st.st_mtime), args.langs, args.no_correct, args.dpi, sorted(rotate.items())])
    cache = Path(args.cache) if args.cache else CACHE_ROOT / f"{args.slug}-{hashlib.sha1(key.encode()).hexdigest()[:10]}"
    cache.mkdir(parents=True, exist_ok=True)
    exe = build_ocr()
    env = ocr_env(args.langs, args.no_correct)

    todo = [p for p in pages if not (cache / f"{p:05d}.json").exists()]
    if len(todo) < len(pages):
        print(f"cache {cache}: {len(pages) - len(todo)} pages done, {len(todo)} to go", file=sys.stderr)
    for i in range(0, len(todo), args.chunk):
        batch = todo[i:i + args.chunk]
        with tempfile.TemporaryDirectory() as t:
            tmp, pngs = Path(t), {}
            for p in batch:
                f = tmp / f"p{p:05d}"
                subprocess.run(["pdftoppm", "-r", args.dpi, "-png", "-singlefile", "-f", str(p), "-l", str(p), str(pdf), str(f)], check=True)
                f = f.with_suffix(".png")
                if rotate.get(p):
                    Image.open(f).rotate(-rotate[p], expand=True).save(f)
                pngs[p] = f
            res = run_ocr(exe, list(pngs.values()), env)
            for p, f in pngs.items():
                (cache / f"{p:05d}.json").write_text(json.dumps(res.get(str(f), [])), encoding="utf-8")
        print(f"OCR {min(i + args.chunk, len(todo))}/{len(todo)} pages", file=sys.stderr)

    off = args.page_offset
    texts, entries, low, found, expected = {}, [], [], {}, {}
    for p in pages:
        obs = json.loads((cache / f"{p:05d}.json").read_text(encoding="utf-8"))
        a = anchor(p, off)
        text = "\n".join(page_lines(obs, bool(args.columns)))
        texts[a] = text
        entries.append((a, f"PDF page {p}.", text))
        if (share := low_conf_share(obs)) > 0.2:
            low.append(f"{a} {share:.0%}")
        found[a], expected[a] = page_numbers(obs), p

    extractor = f"Apple Vision OCR (book-to-wiki extract_ocr_pdf.py), {args.langs}, {args.dpi} dpi" + \
        (", no language correction" if args.no_correct else "") + (f", rotated PDF pages {sorted(rotate)}" if rotate else "") + \
        (", two-column reading" if args.columns else "")
    header = {"type": "raw", "source": f'"{rel_source(pdf, root)}"', "pdf_pages": f"{pages[0]}-{pages[-1]}" if pages else "none", "extractor": extractor}
    intro = [f"Raw OCR of page images, read-only. Anchor: `#p<N>` = " + (f"printed page (PDF page {off:+d}), pages before printed 1: `#pdf<N>`." if off else "PDF page."),
             "Tables lose their structure in OCR: verify numbers against the page image."]
    write_raw(out / f"{args.slug}.md", header, args.title, intro, entries)

    print(f"## {args.slug}: {pdf.name}, {n} PDF pages, extracted {len(pages)}")
    for line in quality_lines(texts):
        print("- " + line)
    print(f"- pages with > 20% low-confidence lines: {low or 'none'}")
    print("- " + offset_check(found, expected, off))
    print(f"- output: {out}; OCR cache: {cache} (delete when the raw file is final)")


if __name__ == "__main__":
    if not shutil.which("swiftc"):
        sys.exit("swiftc not found: Apple Vision OCR needs macOS with Xcode command line tools")
    main()
