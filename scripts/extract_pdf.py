# /// script
# requires-python = ">=3.10"
# dependencies = ["pypdf>=4"]
# ///
"""Extract a PDF that has a text layer (Word export, ABBYY FineReader layer, slides) into raw
markdown with one `## p<N>` heading per page, cross-check pdftotext against pypdf, and report
extraction quality.

Usage:
  uv run scripts/extract_pdf.py <pdf> <slug> "<title>" [options]
Options:
  --page-offset K     anchor = printed page = PDF page + K; pages before printed page 1 get `#pdf<N>`
  --pages A-B,C       only these PDF pages (trial run on a sample)
  --anchor s          anchor prefix: `p` (default, pages) or `s` (slides)
  --split FILE        one raw file per chapter; FILE is TSV: file-slug<TAB>title<TAB>first<TAB>last
                      (PDF pages, inclusive); pages outside every chapter are reported
  --png [--dpi 100]   also render pages to <raw>/<slug>/_pages/p-N.png (N = PDF page) (figures, slides, tables)
  --strip-soft-hyphens  drop U+00AD (ABBYY layers put thousands inside words; grep misses them)
  --vault wiki | --raw-dir DIR | --root DIR   where raw/ is (default <git top>/wiki/raw)
Output: <raw>/<slug>/<slug>.md (or one file per chapter); quality summary on stdout, paste it into
the vault's extraction report. Requires poppler (pdftotext, pdftoppm).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import pypdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (add_output_args, anchor, char_match, offset_check, out_dir, parse_pages,  # noqa: E402
                     printed_numbers, quality_lines, rel_source, write_raw)

THRESHOLD = 0.995


def page_text(pdf: Path, p: int) -> str:
    return subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", "-f", str(p), "-l", str(p), str(pdf), "-"],
                          capture_output=True, text=True, check=True).stdout


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("slug")
    ap.add_argument("title")
    ap.add_argument("--page-offset", type=int, default=0)
    ap.add_argument("--pages")
    ap.add_argument("--anchor", default="p", choices=["p", "s"])
    ap.add_argument("--split")
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--dpi", default="100")
    ap.add_argument("--strip-soft-hyphens", action="store_true")
    add_output_args(ap)
    args = ap.parse_args()

    pdf = Path(args.pdf)
    root, out = out_dir(args, args.slug)
    reader = pypdf.PdfReader(pdf)
    n = len(reader.pages)
    pages = parse_pages(args.pages, n)
    off, pre = args.page_offset, args.anchor

    texts, low, found, expected = {}, [], {}, {}
    for p in pages:
        t = page_text(pdf, p)
        m = char_match(t, reader.pages[p - 1].extract_text() or "")
        if args.strip_soft_hyphens:
            t = t.replace("­", "")
        a = anchor(p, off, pre)
        if m < THRESHOLD:
            low.append(f"{a} {m:.3f}")
        texts[a] = t
        found[a], expected[a] = printed_numbers(t), p

    kind = "slide" if pre == "s" else "page"
    intro = ["Raw extraction, read-only. Anchor: `#%s<N>`" % pre
             + (f" = printed {kind} (PDF page {off:+d}), pages before printed 1: `#pdf<N>`." if off else f" = PDF {kind}.")
             + (" Page images: `_pages/p-N.png`, N = PDF page." if args.png else "")]
    header = {"type": "raw", "source": f'"{rel_source(pdf, root)}"', "pdf_pages": f"{pages[0]}-{pages[-1]}" if pages else "none",
              "extractor": "pdftotext -layout, cross-checked with pypdf"}

    def entries(ps):
        return [(anchor(p, off, pre), f"PDF page {p}." if off else "", texts[anchor(p, off, pre)]) for p in ps]

    unassigned = []
    if args.split:
        chapters = [l.split("\t") for l in Path(args.split).read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
        covered = set()
        for fslug, ctitle, first, last in chapters:
            ps = [p for p in pages if int(first) <= p <= int(last)]
            covered.update(ps)
            write_raw(out / f"{fslug}.md", {**header, "pdf_pages": f"{first}-{last}"}, ctitle, intro, entries(ps))
        unassigned = [p for p in pages if p not in covered]
    else:
        write_raw(out / f"{args.slug}.md", header, args.title, intro, entries(pages))

    if args.png:
        (out / "_pages").mkdir(exist_ok=True)
        for p in pages:
            subprocess.run(["pdftoppm", "-r", args.dpi, "-png", "-singlefile", "-f", str(p), "-l", str(p), str(pdf), str(out / f"_pages/p-{p}")], check=True)

    print(f"## {args.slug}: {pdf.name}, {n} PDF pages, extracted {len(pages)}")
    for line in quality_lines(texts):
        print("- " + line)
    print(f"- pdftotext vs pypdf character match < {THRESHOLD}: {low or 'none'} (low pages: check against the page image)")
    if pre == "p":
        print("- " + offset_check(found, expected, off))
    if args.split:
        print(f"- PDF pages outside every chapter: {unassigned or 'none'}")
    print(f"- output: {out}")


if __name__ == "__main__":
    main()
