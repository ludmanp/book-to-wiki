# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Extract a book photographed page by page (HEIC/JPEG/PNG, one page per photo) into raw markdown
via Apple Vision OCR (macOS), with `## p<N>` headings by the printed page number read from the photo.

Usage:
  uv run scripts/extract_ocr_images.py <photo-dir | photo...> <slug> "<title>" [options]
  (the slug and title are the last two positional arguments; photos are taken in file-name order)
Options:
  --langs L1,L2   Vision languages (default ru-RU,en-US); for languages Vision lacks see extract_ocr_pdf.py
  --no-correct    turn off Vision language correction
  --columns 2     read two-column pages column by column
  --pages FILE    manual page numbers, lines "IMG_1234 57" (photo stem, printed page); use for photos
                  where the number is not found or is read wrong (see the .pages.tsv)
  --vault wiki | --raw-dir DIR | --root DIR   where raw/ is (default <git top>/wiki/raw)
The printed number comes from a short numeric line at the very top or bottom of the photo; photos
without one get `#img<STEM>`. Output: <raw>/<slug>/<slug>.md and <slug>.pages.tsv (photo, page,
low-confidence share, source of the number). Check the TSV for gaps, repeats and jumps before compiling.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import add_output_args, out_dir, quality_lines, rel_source, write_raw  # noqa: E402
from _ocr import build_ocr, low_conf_share, ocr_env, page_lines, page_number, run_ocr  # noqa: E402

EXT = (".heic", ".jpg", ".jpeg", ".png", ".tif", ".tiff")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", nargs="+", help="photo folder or photo files, then slug and title")
    ap.add_argument("--langs", default="ru-RU,en-US")
    ap.add_argument("--no-correct", action="store_true")
    ap.add_argument("--columns", choices=["2"])
    ap.add_argument("--pages")
    add_output_args(ap)
    args = ap.parse_args()
    if len(args.src) < 3:
        ap.error("need photos, slug and title")
    *srcs, slug, title = args.src

    paths = [Path(s) for s in srcs]
    photos = sorted(f for f in paths[0].iterdir() if f.suffix.lower() in EXT) if len(paths) == 1 and paths[0].is_dir() \
        else sorted(paths, key=lambda f: f.name)
    over = {}
    if args.pages:
        for line in Path(args.pages).read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                k, v = line.split()
                over[k] = int(v)

    root, out = out_dir(args, slug)
    exe = build_ocr()
    with tempfile.TemporaryDirectory() as t:
        tmp, jpgs = Path(t), {}
        for p in photos:
            j = tmp / f"{p.stem}.jpg"
            subprocess.run(["sips", "-s", "format", "jpeg", "-Z", "3000", str(p), "--out", str(j)], check=True, capture_output=True)
            jpgs[p] = j
        res = run_ocr(exe, list(jpgs.values()), ocr_env(args.langs, args.no_correct))

    entries, texts, tsv, seen = [], {}, ["photo\tpage\tlow_conf_share\tnumber_from"], {}
    for p in photos:
        obs = res.get(str(jpgs[p]), [])
        auto = page_number(obs)
        n = over.get(p.stem, auto)
        a = f"p{n}" if n is not None else f"img{p.stem}"
        if a in seen:
            a = f"{a}-{p.stem}"
        seen[a] = p.stem
        text = "\n".join(page_lines(obs, bool(args.columns)))
        texts[a] = text
        entries.append((a, f"Photo {p.name}.", text))
        tsv.append(f"{p.stem}\t{'' if n is None else n}\t{low_conf_share(obs)}\t{'manual' if p.stem in over else ('photo' if auto is not None else 'none')}")

    folder = rel_source(paths[0] if len(paths) == 1 else paths[0].parent, root)
    header = {"type": "raw", "source": f'"{folder}"', "photos": len(photos),
              "extractor": f"Apple Vision OCR (book-to-wiki extract_ocr_images.py), {args.langs}" + (", no language correction" if args.no_correct else "")}
    intro = ["Raw OCR of page photos, read-only. Anchor: `#p<N>` = printed page; `#img<NAME>` = photo without a printed number.",
             "Tables lose their structure in OCR: verify numbers against the photo named under each heading."]
    write_raw(out / f"{slug}.md", header, title, intro, entries)
    (out / f"{slug}.pages.tsv").write_text("\n".join(tsv) + "\n", encoding="utf-8")

    nums = sorted(int(r.split("\t")[1]) for r in tsv[1:] if r.split("\t")[1])
    gaps = [f"{a + 1}-{b - 1}" if b - a > 2 else str(a + 1) for a, b in zip(nums, nums[1:]) if b - a > 1]
    dups = sorted({x for x in nums if nums.count(x) > 1})
    print(f"## {slug}: {len(photos)} photos")
    for line in quality_lines(texts):
        print("- " + line)
    print(f"- photos without a detected page number: {[r.split(chr(9))[0] for r in tsv[1:] if not r.split(chr(9))[1]] or 'none'}")
    print(f"- printed pages missing between photos: {gaps or 'none'}; repeated numbers: {dups or 'none'}")
    print(f"- output: {out}")


if __name__ == "__main__":
    if not shutil.which("swiftc"):
        sys.exit("swiftc not found: Apple Vision OCR needs macOS with Xcode command line tools")
    main()
