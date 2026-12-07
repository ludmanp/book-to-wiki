# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Check compiled notes of an Obsidian vault built from books.

Checks (errors unless marked):
  frontmatter   required keys present (--required, default type,status,sources,updated)
  links         [[target]] and [[target#anchor]] resolve (by path or unique file name); heading anchors exist
  pages         every page cited in the text, "(p. 12)", "(pp. 12-14)", "(с. 12)", "(стр. 12)", has an
                anchor of that page among the note's `sources:`; --fix adds the missing anchor when all
                raw files in sources belong to one book and exactly one file of that book has the page
                heading. A book is a folder raw/<slug>/ (a book split into chapter files counts once,
                chapters not yet in sources are searched too) or a single file directly under raw/.
                Several books in sources: the book is ambiguous, fix by hand (candidates are listed).
                Notes of --pointer-types with no raw file in sources (indexes, logs, reports that
                mention pages as pointers) are not checked.
  see_also      symmetric: A lists B in see_also, then B lists A
  punctuation   en/em dash, middle dot, "]].," or "]].." left by automatic link appending
  size          words in the body outside --words (default 200-500), skipped for --hub-types (warning)

Usage:
  uv run scripts/check_notes.py <vault> [--only DIR ...] [--skip raw/ --skip templates/] [--fix]
         [--required type,status,sources,updated] [--words 200-500] [--hub-types hub,meta]
         [--page-prefix p] [--pointer-types hub,meta]
  --only limits the notes checked (links are still resolved against the whole vault).
Exit 1 when errors remain.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

LINK = re.compile(r"\[\[([^\]|#\\]*)(?:#([^\]|\\]*))?(?:\\?\|[^\]]*)?\]\]")
CITE = re.compile(r"\(([^()]*?\b(?:pp?|с|стр|lpp|S)\.\s*\d[^()]*)\)")
PAGE = re.compile(r"\b(?:pp?|с|стр|lpp|S)\.\s*(\d+)(?:\s*[-\u2013]\s*(\d+))?")
PUNCT = [(re.compile("[\u2013\u2014]"), "en/em dash"), (re.compile("\u00b7"), "middle dot"),
         (re.compile(r"\]\]\.[,.]"), "']].,' or ']]..' after link appending")]


def split_fm(text: str) -> tuple[str | None, str]:
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---", 4)
    if end < 0:
        return None, text
    return text[4:end], text[end + 4:].lstrip("-\n")


def fm_keys(fm: str) -> dict[str, str]:
    keys, cur = {}, None
    for line in fm.splitlines():
        m = re.match(r"^([A-Za-z_][\w-]*):(.*)$", line)
        if m:
            cur = m.group(1)
            keys[cur] = m.group(2).strip()
        elif cur and line.startswith((" ", "\t")):
            keys[cur] += "\n" + line
    return keys


def fm_list(value: str) -> list[str]:
    """Inline [a, "b"] or block '- a' list; wikilink brackets are kept."""
    v = value.strip()
    if v.startswith("[") and not v.startswith("[["):
        items = re.findall(r'"[^"]*"|\'[^\']*\'|[^,\[\]]+', v[1:-1] if v.endswith("]") else v[1:])
    else:
        items = [l.strip()[1:] for l in v.splitlines() if l.strip().startswith("-")]
    return [i.strip().strip("'\"").strip() for i in items if i.strip().strip("'\"").strip()]


def headings(text: str) -> set[str]:
    return {m.group(1).strip() for m in re.finditer(r"^#{1,6}\s+(.+)$", text, re.M)}


def strip_code(text: str) -> str:
    return re.sub(r"`[^`\n]*`", "", re.sub(r"```.*?```", "", text, flags=re.S))


def link_name(item: str) -> str:
    m = LINK.search(item)
    return Path((m.group(1) if m else item).strip()).name.removesuffix(".md")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("vault")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--skip", action="append", default=None)
    ap.add_argument("--required", default="type,status,sources,updated")
    ap.add_argument("--words", default="200-500")
    ap.add_argument("--hub-types", default="hub,meta")
    ap.add_argument("--page-prefix", default="p")
    ap.add_argument("--pointer-types", default="hub,meta")
    ap.add_argument("--fix", action="store_true")
    args = ap.parse_args()

    vault = Path(args.vault).resolve()
    skip = tuple(args.skip if args.skip is not None else ["raw/", "templates/", "CLAUDE.md", "AGENTS.md"])
    required = [k for k in args.required.split(",") if k]
    lo, hi = map(int, args.words.split("-"))
    hub_types = set(args.hub_types.split(","))
    pre = args.page_prefix
    pointer_types = set(args.pointer_types.split(","))

    notes = {p.relative_to(vault).as_posix(): p for p in vault.rglob("*.md") if ".obsidian" not in p.parts}
    by_stem: dict[str, list[str]] = {}
    for rel in notes:
        by_stem.setdefault(Path(rel).stem, []).append(rel)
    cache: dict[str, str] = {}

    def text(rel: str) -> str:
        if rel not in cache:
            cache[rel] = notes[rel].read_text(encoding="utf-8")
        return cache[rel]

    def book_of(raw: str) -> str:
        parts = raw.removesuffix(".md").split("/")
        i = parts.index("raw")
        return "/".join(parts[:i + 2])

    def page_files(book: str, page: int) -> list[str]:
        files = [r for r in notes if r.removesuffix(".md") == book or r.startswith(book + "/")]
        return sorted(r.removesuffix(".md") for r in files if f"{pre}{page}" in headings(text(r)))

    def resolve(target: str) -> str | None:
        cand = target if target.endswith(".md") else target + ".md"
        if cand in notes:
            return cand
        hits = by_stem.get(Path(target).name, [])
        return hits[0] if len(hits) == 1 and "/" not in target else None

    checked = [r for r in sorted(notes) if not r.startswith(skip) and (not args.only or any(r.startswith(o.rstrip("/") + "/") or r == o for o in args.only))]
    errors, warnings, fixed = [], [], []
    see_also: dict[str, set[str]] = {}

    for rel in checked:
        t = text(rel)
        fm, body = split_fm(t)
        keys = fm_keys(fm) if fm is not None else {}
        if fm is None:
            errors.append(f"{rel}: no frontmatter")
        else:
            miss = [k for k in required if k not in keys]
            if miss:
                errors.append(f"{rel}: frontmatter missing {miss}")
        for rx, what in PUNCT:
            for m in rx.finditer(t):
                line = t.count("\n", 0, m.start()) + 1
                errors.append(f"{rel}:{line}: {what}")
                break

        clean = strip_code(t)
        for m in LINK.finditer(clean):
            target, anc = m.group(1).strip(), (m.group(2) or "").strip()
            if not target:
                continue
            hit = resolve(target)
            if hit is None:
                n = len(by_stem.get(Path(target).name, []))
                errors.append(f"{rel}: link [[{target}]] " + ("ambiguous" if n > 1 else "unresolved"))
            elif anc and anc not in headings(text(hit)):
                errors.append(f"{rel}: anchor #{anc} not found in {hit}")

        srcs = fm_list(keys.get("sources", ""))
        src_anchors: dict[str, set[str]] = {}
        for s in srcs:
            m = LINK.search(s)
            if m:
                src_anchors.setdefault(m.group(1).strip(), set()).add((m.group(2) or "").strip())
        all_anchors = set().union(*src_anchors.values()) if src_anchors else set()
        missing = []
        for c in CITE.finditer(strip_code(body)):
            for pm in PAGE.finditer(c.group(1)):
                a, b = int(pm.group(1)), int(pm.group(2) or pm.group(1))
                if not any(f"{pre}{x}" in all_anchors for x in range(a, b + 1)):
                    missing.append(a)
        missing = sorted(set(missing))
        raws = [s for s in src_anchors if s.startswith("raw/") or "/raw/" in s]
        if missing and not raws and keys.get("type", "").strip() in pointer_types:
            missing = []
        if missing:
            books = sorted({book_of(r) for r in raws})
            found = {x: page_files(books[0], x) for x in missing} if len(books) == 1 else {}
            fixable = {x: f[0] for x, f in found.items() if len(f) == 1}
            inline = keys.get("sources", "").strip().startswith("[") and keys.get("sources", "").strip() != "[]"
            if inline:
                fixable = {}  # inline list: appending block items would break YAML
            if args.fix and fixable and fm is not None:
                add = "".join(f'\n  - "[[{f}#{pre}{x}]]"' for x, f in fixable.items())
                new_fm = re.sub(r"^(sources:[^\n]*(?:\n[ \t]+-[^\n]*)*)", lambda m: m.group(1).replace("sources: []", "sources:") + add, fm, count=1, flags=re.M)
                cache[rel] = t = t.replace(fm, new_fm, 1)
                notes[rel].write_text(t, encoding="utf-8")
                fixed.append(f"{rel}: added {[f'{pre}{x}' for x in fixable]} to sources")
                missing = [x for x in missing if x not in fixable]
            if missing:
                if not books:
                    why = " (no raw file in sources: add by hand)"
                elif len(books) > 1:
                    hints = {x: [b.split("/")[-1] for b in books if page_files(b, x)] for x in missing}
                    why = f" ({len(books)} books in sources, add by hand; page found in {hints})"
                else:
                    why = "".join(f" (p{x} in {len(found[x])} files of the book)" for x in missing if len(found.get(x, [])) > 1)
                errors.append(f"{rel}: pages cited in text but not in sources: {missing}{why}")

        see_also[Path(rel).stem] = {link_name(i) for i in fm_list(keys.get("see_also", ""))}
        if keys.get("type", "").strip() not in hub_types:
            words = len(re.findall(r"\w+", strip_code(body)))
            if not lo <= words <= hi:
                warnings.append(f"{rel}: {words} words, outside {lo}-{hi}")

    stems = {Path(r).stem for r in checked}
    for a in sorted(stems):
        for b in sorted(see_also.get(a, ())):
            if b in stems and a not in see_also.get(b, set()):
                errors.append(f"{a}: see_also {b}, but {b} does not list {a}")
            elif b not in by_stem:
                errors.append(f"{a}: see_also {b} does not exist")

    for f in fixed:
        print("fixed: " + f)
    for w in warnings:
        print("warning: " + w)
    for e in errors:
        print(e)
    print(f"{len(checked)} notes checked, {len(errors)} errors, {len(warnings)} warnings, {len(fixed)} fixed")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
