"""Shared helpers for the book-to-wiki extraction scripts: project root, raw output folder,
page selection, character-multiset comparison, printed page number detection, raw file writer."""
from __future__ import annotations

import re
import subprocess
import unicodedata
from collections import Counter
from pathlib import Path


def project_root() -> Path:
    """Git top level of the current directory, else the current directory."""
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return Path(r.stdout.strip()) if r.returncode == 0 else Path.cwd()


def add_output_args(ap) -> None:
    ap.add_argument("--vault", default="wiki", help="vault folder, relative to the project root (default: wiki)")
    ap.add_argument("--raw-dir", help="raw folder; default <project root>/<vault>/raw")
    ap.add_argument("--root", help="project root; default git top level or the current directory")


def out_dir(args, slug: str) -> tuple[Path, Path]:
    root = Path(args.root).resolve() if args.root else project_root()
    raw = Path(args.raw_dir).resolve() if args.raw_dir else root / args.vault / "raw"
    out = raw / slug
    out.mkdir(parents=True, exist_ok=True)
    return root, out


def rel_source(path: Path, root: Path) -> str:
    """Source path relative to the project root when it lies inside it (as given or resolved,
    so a symlink inside the project also works), else the absolute path."""
    for p in (Path(path).absolute(), Path(path).resolve()):
        for r in (root, root.resolve()):
            try:
                return p.relative_to(r).as_posix()
            except ValueError:
                pass
    return Path(path).absolute().as_posix()


def parse_pages(spec: str | None, n: int) -> list[int]:
    """'5-8,10' -> [5, 6, 7, 8, 10] (PDF pages, 1-based, clipped to 1..n). None -> all pages."""
    if not spec:
        return list(range(1, n + 1))
    pages = set()
    for part in spec.split(","):
        a, _, b = part.strip().partition("-")
        pages.update(range(int(a), int(b or a) + 1))
    return sorted(p for p in pages if 1 <= p <= n)


def char_bag(s: str) -> Counter:
    s = unicodedata.normalize("NFC", s).replace("­", "")
    return Counter(c for c in s if not c.isspace())


def char_match(a: str, b: str) -> float:
    """Share of non-whitespace characters two extractions have in common, as multisets:
    reading order and spurious spaces do not count as differences."""
    ca, cb = char_bag(a), char_bag(b)
    total = sum(ca.values()) + sum(cb.values())
    if total == 0:
        return 1.0
    return 1 - sum(((ca - cb) + (cb - ca)).values()) / total


NUM_LINE = re.compile(r"^\s*(?:[-\u2013\u2014]\s*)?(\d{1,4})(?:\s*[-\u2013\u2014])?\s*$|^.{3,}\s{3,}(\d{1,4})\s*$|^\s*(\d{1,4})\s{3,}\S")


def printed_numbers(text: str) -> list[int]:
    """Candidate printed page numbers from running headers and footers of extracted text: a line
    of digits only, or digits separated by wide space from the header text, in the first or last
    2 non-empty lines."""
    lines = [l for l in text.splitlines() if l.strip()]
    out = []
    for line in lines[:2] + lines[-2:]:
        m = NUM_LINE.match(line)
        if m:
            out.append(int(next(g for g in m.groups() if g)))
    return out


def offset_check(found: dict[str, list[int]], pdf_page: dict[str, int], offset: int) -> str:
    """found: anchor -> candidate numbers read in the page's header/footer; pdf_page: anchor -> PDF
    page. Reports how many pages carry the number the anchor claims and the most common
    difference printed - PDF page (a scan may also carry a stamped PDF page number)."""
    pages = [a for a, c in found.items() if c]
    agree = [a for a in pages if pdf_page[a] + offset in found[a]]
    deltas = Counter(d for a in pages for d in {n - pdf_page[a] for n in found[a]})
    s = f"offset check: {len(agree)} of {len(pages)} pages with a number in the header/footer carry the anchor's number"
    if deltas:
        top = ", ".join(f"{d:+d} on {k} pages" for d, k in deltas.most_common(3))
        s += f"; most common printed - PDF difference: {top} (anchor offset used: {offset:+d})"
    bad = [a for a in pages if a not in agree]
    if bad:
        s += f"; pages without the anchor's number: {bad[:25]}" + (" ..." if len(bad) > 25 else "")
    return s


def anchor(pdf_page: int, offset: int, prefix: str = "p") -> str:
    """Anchor for a PDF page: printed page = PDF page + offset; pages before printed page 1
    get `pdf<N>`."""
    n = pdf_page + offset
    return f"{prefix}{n}" if n >= 1 else f"pdf{pdf_page}"


def write_raw(path: Path, header: dict, title: str, intro: list[str], pages: list[tuple[str, str, str]]) -> None:
    """pages: (anchor, note line or '', text). Each page is a `## <anchor>` heading with the
    text in a fenced block, so Obsidian links `[[raw/<slug>/<file>#p12]]` resolve."""
    parts = ["---", *(f"{k}: {v}" for k, v in header.items()), "---", "", f"# {title}", "", *intro, ""]
    for a, note, text in pages:
        parts += [f"## {a}", ""] + ([note, ""] if note else []) + ["```text", text.rstrip("\n\f ").replace("```", "'''"), "```", ""]
    path.write_text("\n".join(parts), encoding="utf-8")


def quality_lines(texts: dict[str, str]) -> list[str]:
    """Generic per-page flags: empty and short pages, soft hyphens, replacement characters."""
    short = [a for a, t in texts.items() if len("".join(t.split())) < 200]
    empty = [a for a, t in texts.items() if not t.strip()]
    shy = sum(t.count("­") for t in texts.values())
    bad = [a for a, t in texts.items() if "�" in t]
    out = [f"pages: {len(texts)}",
           f"empty pages: {empty or 'none'}",
           f"pages with < 200 characters: {short or 'none'}"]
    if shy:
        out.append(f"soft hyphens U+00AD in text: {shy} (grep misses words split by them; rerun with --strip-soft-hyphens)")
    if bad:
        out.append(f"pages with U+FFFD (encoding loss): {bad}")
    return out
