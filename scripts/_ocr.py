"""Apple Vision OCR helpers: build the Swift tool once, run it, rebuild text lines from boxes in
pdftotext -layout style, read two-column pages column by column, find the printed page number."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
COLS = 120
LOW_CONF = 0.5
CACHE_ROOT = Path(os.environ.get("BOOK_TO_WIKI_CACHE", Path.home() / "Library/Caches/book-to-wiki"))


def build_ocr() -> Path:
    """Compile ocr_vision.swift into the cache (rebuilt when the source changes)."""
    src = HERE / "ocr_vision.swift"
    h = hashlib.sha1(src.read_bytes()).hexdigest()[:10]
    exe = CACHE_ROOT / "bin" / f"ocr_vision-{h}"
    if not exe.exists():
        exe.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["swiftc", "-O", str(src), "-o", str(exe)], check=True)
    return exe


def ocr_env(langs: str, no_correct: bool) -> dict:
    return {**os.environ, "OCR_LANGS": langs, **({"OCR_NOCORRECT": "1"} if no_correct else {})}


def run_ocr(exe: Path, images: list[Path], env: dict) -> dict[str, list]:
    """image path -> list of boxes [x, y, w, h, confidence, text]."""
    res = subprocess.run([str(exe), *map(str, images)], capture_output=True, text=True, check=True, env=env).stdout
    out = {}
    for line in res.splitlines():
        d = json.loads(line)
        out[d["file"]] = d["obs"]
    return out


def layout(obs: list) -> list[str]:
    """Group OCR boxes into text lines: same line if vertical centres are close and the boxes
    do not overlap horizontally (skewed photos otherwise interleave neighbouring lines)."""
    lines = []
    for o in sorted(obs, key=lambda o: o[1] + o[3] / 2):
        yc = o[1] + o[3] / 2
        last = lines[-1] if lines else None
        if last and abs(last["yc"] - yc) < max(o[3], last["h"]) * 0.6 and all(
                o[0] >= i[0] + i[2] - 0.005 or o[0] + o[2] <= i[0] + 0.005 for i in last["items"]):
            last["items"].append(o)
        else:
            lines.append({"yc": yc, "h": o[3], "items": [o]})
    out = []
    for line in lines:
        s = ""
        for o in sorted(line["items"], key=lambda o: o[0]):
            col = int(o[0] * COLS)
            s += (" " * (col - len(s)) if col > len(s) else (" " if s else "")) + o[5]
        out.append(s.rstrip())
    return out


def two_columns(obs: list) -> list[str] | None:
    """Reading order for a two-column page, or None if no gutter: boxes that end left of the
    gutter, boxes that start right of it, and full-width boxes that split the page into bands."""
    body = [o for o in obs if o[3] < 0.03]
    for g in [x / 100 for x in range(44, 57)]:
        left = [o for o in body if o[0] + o[2] <= g]
        right = [o for o in body if o[0] >= g]
        if len(left) + len(right) >= 0.85 * len(body) and len(left) > 10 and len(right) > 10:
            break
    else:
        return None
    full = sorted((o for o in obs if o[0] < g < o[0] + o[2]), key=lambda o: o[1])
    out, top = [], 0.0
    for cut in full + [None]:
        bottom = cut[1] if cut else 1.1
        for side, shift in ((left, 0.0), (right, g - 0.05)):
            band = [[o[0] - shift, *o[1:]] for o in side if top <= o[1] < bottom]
            if band:
                out += layout(band) + [""]
        if cut:
            out += layout([cut])
            top = cut[1] + cut[3] / 2
    return out


def page_lines(obs: list, columns: bool) -> list[str]:
    return (two_columns(obs) if columns else None) or layout(obs)


def page_numbers(obs: list, edge_lines: int = 3) -> list[int]:
    """Candidate printed page numbers: digit-only boxes with at most `edge_lines` text lines above
    or below them (running header or footer; photos and photographed scans have wide margins,
    so a fixed band of the page height misses them). Outermost first."""
    def lines_beyond(o, above: bool) -> int:
        ys = sorted({round(i[1] + i[3] / 2, 3) for i in obs if (i[1] + i[3] < o[1]) if above} if above else
                    {round(i[1] + i[3] / 2, 3) for i in obs if i[1] > o[1] + o[3]})
        merged = [y for k, y in enumerate(ys) if k == 0 or y - ys[k - 1] > 0.005]
        return len(merged)
    out = []
    edge = [o for o in obs if lines_beyond(o, True) <= edge_lines or lines_beyond(o, False) <= edge_lines]
    for o in sorted(edge, key=lambda o: -abs(o[1] - 0.5)):
        t = o[5].strip()
        # a number alone, or glued by OCR to the running header text on a skewed photo
        m = re.fullmatch(r"\d{1,4}", t) or re.match(r"^(\d{1,4})\s+\D", t) or re.search(r"\D\s+(\d{1,4})$", t)
        if m:
            out.append(int(m.group(1) if m.groups() else m.group(0)))
    return out


def page_number(obs: list) -> int | None:
    c = page_numbers(obs)
    return c[0] if c else None


def low_conf_share(obs: list) -> float:
    conf = [o[4] for o in obs]
    return round(sum(c < LOW_CONF for c in conf) / len(conf), 2) if conf else 0.0
