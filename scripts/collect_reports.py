# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Merge the reports of compiling subagents (format: references/report-format.md) into one
summary for the main agent: coverage, additions grouped by target note, glossary with conflicts,
open questions, bad pages, and a check of created files against the planned names.

Usage:
  uv run scripts/collect_reports.py <report.md>... [--vault DIR] [--planned HUB.md ...] [-o summary.md]
  --planned  book hub(s) holding the fixed list of note names: every [[link]] in them is a planned
             note; the summary lists planned notes with no file and created notes not in the plan.
  --vault    resolve "Files" entries and planned names against this vault.
Exit 1 when a report is missing a required section or a listed file does not exist.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SECTIONS = ["Files", "Coverage", "Additions to other notes", "Glossary", "Open questions", "Bad pages"]
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")


def sections(text: str) -> dict[str, str]:
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            cur = m.group(1)
            out[cur] = ""
        elif cur:
            out[cur] += line + "\n"
    return out


def table_rows(block: str) -> list[list[str]]:
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in block.splitlines() if l.strip().startswith("|")]
    return [r for r in rows[1:] if not all(set(c) <= set("-: ") for c in r)]


def bullets(block: str) -> list[str]:
    items, cur = [], None
    for line in block.splitlines():
        if line.startswith("- "):
            cur = line[2:].strip()
            items.append(cur)
        elif cur is not None and line.startswith("  ") and line.strip():
            items[-1] += " " + line.strip()
    return [i for i in items if i.lower() not in ("none", "нет", "-")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reports", nargs="+")
    ap.add_argument("--vault")
    ap.add_argument("--planned", action="append", default=[])
    ap.add_argument("-o", "--out")
    args = ap.parse_args()
    vault = Path(args.vault) if args.vault else None

    problems, files, coverage, additions, glossary, questions, bad = [], [], [], {}, {}, [], []
    for rp in args.reports:
        name = Path(rp).stem
        sec = sections(Path(rp).read_text(encoding="utf-8"))
        for s in SECTIONS:
            if s not in sec:
                problems.append(f"{rp}: section '## {s}' missing")
        for item in bullets(sec.get("Files", "")):
            path = item.split("|")[0].strip().strip("`")
            files.append((name, path, item))
            if vault and not (vault / path).exists():
                problems.append(f"{rp}: listed file {path} does not exist")
        coverage += [(name, *r) for r in table_rows(sec.get("Coverage", ""))]
        target = None
        for line in sec.get("Additions to other notes", "").splitlines():
            m = re.match(r"^###\s+(.+)$", line)
            if m:
                target = LINK.sub(lambda x: x.group(1), m.group(1)).strip()
                additions.setdefault(target, [])
            elif line.startswith("- ") and target:
                additions[target].append(f"{line[2:].strip()} [{name}]")
            elif line.startswith("  ") and line.strip() and target and additions[target]:
                additions[target][-1] = additions[target][-1][: -len(f" [{name}]")] + " " + line.strip() + f" [{name}]"
        for r in table_rows(sec.get("Glossary", "")):
            if len(r) >= 2:
                glossary.setdefault(r[0], []).append((r[1], r[2] if len(r) > 2 else "", name))
        questions += [f"{q} [{name}]" for q in bullets(sec.get("Open questions", ""))]
        bad += [f"{b} [{name}]" for b in bullets(sec.get("Bad pages", ""))]

    out = ["# Summary of compile reports", "", f"Reports: {len(args.reports)}; files: {len(files)}", ""]
    if problems:
        out += ["## Problems", *[f"- {p}" for p in problems], ""]
    if args.planned:
        planned = {Path(m.group(1).strip()).name for h in args.planned for m in LINK.finditer(Path(h).read_text(encoding="utf-8"))}
        created = {Path(p).stem for _, p, _ in files}
        existing = {p.stem for p in vault.rglob("*.md")} if vault else created
        out += ["## Plan check",
                f"- planned notes without a file: {sorted(planned - existing) or 'none'}",
                f"- created notes not in the plan: {sorted(created - planned) or 'none'}", ""]
    out += ["## Coverage", "", "| Report | Section | Pages | Result |", "|---|---|---|---|"]
    out += [f"| {' | '.join(c[:4])} |" for c in coverage] + [""]
    nc = [c for c in coverage if len(c) > 3 and "not compiled" in c[3].lower()]
    out += [f"Sections not compiled: {len(nc)} of {len(coverage)}", ""]
    out += ["## Additions to other notes", ""]
    for t, items in sorted(additions.items()):
        out += [f"### {t}", *[f"- {i}" for i in items], ""]
    out += ["## Glossary", "", "| Term | Translation | Page | Report | Conflict |", "|---|---|---|---|---|"]
    for term, vals in sorted(glossary.items()):
        conflict = "yes" if len({v[0].lower() for v in vals}) > 1 else ""
        for v in vals:
            out.append(f"| {term} | {v[0]} | {v[1]} | {v[2]} | {conflict} |")
    out += ["", "## Open questions", *[f"- {q}" for q in questions], "", "## Bad pages", *[f"- {b}" for b in bad], ""]

    text = "\n".join(out)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"summary written to {args.out}")
    else:
        print(text)
    for p in problems:
        print("problem: " + p, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
