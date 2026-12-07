# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Compare two independent transcriptions of the same printed tables (CSV, same header) cell by cell.

Usage:
  uv run scripts/compare_transcriptions.py <A.csv | dir_A> <B.csv | dir_B> --key col1,col2 [--ignore col]
  Directories: files with the same name are compared pairwise; a file present on one side only is reported.
  --key      columns that identify a cell (e.g. table,page,row,column); duplicate keys are reported
  --ignore   columns left out of the comparison (reader notes, "unsure" flags)
Values are compared after trimming spaces and unifying the decimal comma. Exit 1 on any difference.
Rows that differ are re-read on the page image by a third reader or by hand; do not average.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path


def norm(v: str) -> str:
    return " ".join((v or "").split()).replace(",", ".")


def load(path: Path, key: list[str], problems: list[str]) -> dict[tuple, dict]:
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for i, r in enumerate(csv.DictReader(f), 2):
            k = tuple(norm(r.get(c, "")) for c in key)
            if k in rows:
                problems.append(f"{path.name}:{i}: duplicate key {k}")
            rows[k] = r
    return rows


def compare(a: Path, b: Path, key: list[str], ignore: set[str]) -> tuple[int, list[str]]:
    problems: list[str] = []
    ra, rb = load(a, key, problems), load(b, key, problems)
    cells = 0
    for k in sorted(set(ra) | set(rb)):
        if k not in rb:
            problems.append(f"{a.name}: {k} only in A")
            continue
        if k not in ra:
            problems.append(f"{a.name}: {k} only in B")
            continue
        for col in ra[k]:
            if col in key or col in ignore:
                continue
            cells += 1
            if norm(ra[k][col]) != norm(rb[k].get(col, "")):
                problems.append(f"{a.name}: {dict(zip(key, k))} {col}: A={ra[k][col]!r} B={rb[k].get(col, '')!r}")
    return cells, problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--key", required=True)
    ap.add_argument("--ignore", default="")
    args = ap.parse_args()
    key, ignore = args.key.split(","), set(filter(None, args.ignore.split(",")))
    a, b = Path(args.a), Path(args.b)
    pairs, problems = [], []
    if a.is_dir():
        na, nb = {p.name for p in a.glob("*.csv")}, {p.name for p in b.glob("*.csv")}
        problems += [f"{n}: only in A" for n in sorted(na - nb)] + [f"{n}: only in B" for n in sorted(nb - na)]
        pairs = [(a / n, b / n) for n in sorted(na & nb)]
    else:
        pairs = [(a, b)]
    total = 0
    for pa, pb in pairs:
        cells, pr = compare(pa, pb, key, ignore)
        total += cells
        problems += pr
    for p in problems:
        print(p)
    print(f"{len(pairs)} file pair(s), {total} cells compared, {len(problems)} differences or problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
