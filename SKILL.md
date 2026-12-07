---
name: book-to-wiki
description: Use when a book, manual or long document (PDF with a text layer, scanned PDF, or photos of pages) has to become part of a knowledge base for LLM agents - an Obsidian or markdown vault with page-anchored raw text and atomic notes that cite pages. Triggers - "add this book to the wiki", "compile the manual into notes", "OCR this scan into the vault", "make the book usable as agent context", "book as context", "добавь книгу в wiki", "разбери книгу в заметки", /book-to-wiki.
---

# book-to-wiki

A book becomes three layers: **raw** (page-by-page text, read-only, made by scripts, one anchor
per printed page), **notes** (atomic, one concept each, every claim traceable to a page), and
**hubs** (book hub mapping every chapter to notes or to a reason it is not compiled). Agents then
load one note and its neighbours instead of a chapter, and a human can check any claim on its page.

The vault's conventions come from the project; this skill brings the method and the scripts.
Scripts live in `scripts/` next to this file; run them as `uv run <skill dir>/scripts/<name>.py`.

## Process

| Phase | Output | Reference |
|---|---|---|
| 0. Profile | conventions of this vault, written down | `references/project-profile.md` |
| 1. Extract | `raw/<slug>/` by script, extraction report, source register row | `references/extraction.md` |
| 2. Numbers | data CSV from transcriptions, if the book has tables to compute with | `references/tables-and-numbers.md` |
| 3. Plan | book hub with full contents and the fixed list of note names | `references/note-template.md` |
| 4. Compile | notes by parallel subagents, one report each | `references/brief-common.md`, `brief-group.md`, `report-format.md` |
| 5. Merge | additions applied, glossary, open questions, hubs updated | `scripts/collect_reports.py` |
| 6. Check | `check_notes.py` clean, duplicates checked | `scripts/check_notes.py` |
| 7. Review | independent sample of claims checked against pages, fixes | `references/review.md` |
| 8. Record | lint log line, register, report final | project profile |

### 0. Profile
Read the project's instructions and the vault's rules, fill the profile table. Ask the user once
for every missing value, with defaults; offer to write the answers into the vault's `CLAUDE.md`.
Do not invent a folder, prefix or template the project does not have without asking.
Where the project and this skill differ (template fields, names, folders), the project wins.
Punctuation and style rules of the project apply to notes and hubs; raw files keep what the
script produced.

### 1. Extract
- Choose the script by source type (table in `extraction.md`). Run it on a 10-20 page sample
  with `--pages` first: check offset, columns, rotation, language, character match.
- Start long OCR in the background first and work on text-layer books meanwhile.
- The scripts default to offset 0. Take the offset from the sample's offset check (most common
  printed - PDF difference; a `+0` on every page of a scan is usually a stamped PDF number),
  confirm it by reading the running header on 2 page images, rerun with `--page-offset`
  (the OCR cache makes the rerun instant). Pages where no number was detected: read on the image.
- Paste the script summary into the extraction report and add what you saw on the sample.
  The offset check must agree over the whole book; spot-check 5 pages spread over it.
- Raw files are never edited by hand: not even a dash, a typo or an OCR error. A wrong raw file is
  fixed by rerunning the script with other options; known errors go into the report.

### 2. Numbers
Tables, norms, keys and coefficients are transcribed from the page images by two independent
readers, compared with `compare_transcriptions.py`, checked by invariants and recomputation;
data files are built by a script. OCR is only a recall check.

### 3. Plan
The hub is required for every run, including one note from ten pages: it is the only place that
says which parts of the book are in the vault and which are not. For a partial extraction it
lists the whole contents and marks chapters outside this run "not compiled yet: pages not
extracted" or "not compiled yet: outside this run".
- Extract the table of contents pages too, even when the run covers one chapter.
- Build the book hub from the raw table of contents before any compiling: every chapter with its
  pages, and next to it the note names or "not compiled: <reason>".
- Before fixing a name, grep the vault for the concept (names, aliases): extend an existing note
  instead of creating a second one.
- Decide shared concepts now: one note, or a pair with `see_also` both ways.
- The names in the hub are the plan; compilers create exactly those.

### 4. Compile
- Up to about 3 notes: compile yourself, with the same rules, and still write the report.
- More: one `general-purpose` subagent per chapter or module (5-16 notes), all launched in one
  message. Common brief once in a file; group brief per subagent: pages with a margin of 2,
  own names, all other names for links, bad pages in range, shared-concept decisions.
- Subagents write only their own files and return additions for other notes in the report.

### 5. Merge
- `uv run scripts/collect_reports.py <reports> --vault <vault> --planned <book hub>` gives coverage,
  additions grouped by target note, glossary with conflicts, open questions, bad pages, and the
  plan check (planned without a file, created outside the plan).
- Additions to other notes: apply them yourself or hand the merged list to a `worker` subagent
  with the target notes named; the worker only appends what is listed.
- Update the book hub (coverage, problem pages), the glossary, open questions.

### 6. Check
- `uv run scripts/check_notes.py <vault> --only <section>` plus the project's own checker.
  `--fix` adds a page cited in the text to `sources:` when all raw sources of the note are one
  book (`raw/<slug>/`, chapter files included) and one file of it has the page heading; with
  several books it lists where the page exists, pick the book by the claim. `--pointer-types`
  (default `hub,meta`) exempts notes with no raw source that cite pages only as pointers.
- Grep note titles and aliases for duplicates across the section.
- Every chapter of the hub has a note or a reason.

### 7. Review
Required for every run, including two notes compiled by yourself: checking your own notes, even
against page images, finds less than a reader who did not write them. Small runs: the reviewer
checks every claim of the new notes; large runs: a random sample.
A fresh subagent on the strongest model checks a random sample of claims against the raw pages
(`review.md`). Review is not optional: on a 274-note run it found 3 wrong claims in 53 (distorted
numbers, an instrument name from general knowledge). Fix each finding from the page and grep for
the same error pattern in other notes.

### 8. Record
Lint-log line (what was added, which notes, which reports), source register row, extraction report
final. Delete the OCR cache whose path the script printed once the raw file is final. `status: draft` everywhere; only a human sets `reviewed`.

## Rules learned from real runs
- **Hub and names before subagents.** Without a fixed list parallel compilers create duplicates.
- **Ranges with a margin.** Contents pages differ from real chapter starts by 1-2 pages.
- **No bulk edits by subagents.** A compiler with a script touched other agents' files; the brief
  forbids edits outside its list.
- **After every merge** rerun the checks: pages cited in text present in `sources:`, `see_also`
  symmetric, no `]].,` left by appending to link lists, project punctuation rules.
- **Only the book.** "Not described in the source" plus an open question beats a plausible
  sentence from general knowledge.
- **Pages, not chapters.** Every claim traceable to a printed page; an anchor that does not exist
  or points to the wrong page is an error, not a detail.

## Small runs are not exempt
| Thought | Reality |
|---|---|
| "Only 2 notes, a hub is overkill" | without the hub nobody knows the other 300 pages are missing; it takes minutes |
| "I checked the numbers on the image myself" | the 3 errors in 53 claims were in notes whose authors had checked them |
| "No other note cites these pages, nothing to review" | review checks claims against pages, not consistency between notes |
| "The vault rules do not ask for a hub or a review" | the vault rules give conventions; the method is this skill |

## Common mistakes
| Mistake | Instead |
|---|---|
| Fixing an OCR error or dash inside `raw/` by hand | rerun the script; note the error in the report |
| Sorting OCR lines top to bottom without layout | `extract_ocr_*.py`: lines rebuilt from boxes, columns kept |
| Judging quality only by reading the text | script summary: character match, low-confidence pages, offset check |
| Offset taken from one page | offset check over all pages plus 5 spot checks; scans may carry a stamped PDF number |
| Numbers for data files read from OCR | transcription from images, two readers, invariants |
| Notes in a folder chosen ad hoc | profile from the project, or ask |
| Pages skipped silently | hub row "not compiled: <reason>" |
| Self-check of own notes as the only check | independent review sample |
