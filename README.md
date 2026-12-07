# book-to-wiki

A Claude Code skill that turns a book, manual or long document into a section of a markdown
knowledge base (Obsidian vault) for LLM agents: page-anchored raw text extracted by scripts,
atomic notes where every claim cites a printed page, and hubs that map every chapter to notes.

Sources: PDF with a text layer, scanned PDF, photos of pages. OCR uses Apple Vision (macOS).

## Install
```
git clone https://github.com/ludmanp/book-to-wiki.git
ln -s "$PWD/book-to-wiki" ~/.claude/skills/book-to-wiki
```
Requirements: [uv](https://docs.astral.sh/uv/), poppler (`brew install poppler`), and for OCR
macOS with Xcode command line tools (`swiftc`).

## Contents
- `SKILL.md`: when to use the skill and the process.
- `references/`: project profile, extraction, tables and numbers, briefs and report format for
  compiling subagents, note and hub templates, review brief.
- `scripts/`: `extract_pdf.py`, `extract_ocr_pdf.py`, `extract_ocr_images.py` (+ `ocr_vision.swift`),
  `compare_transcriptions.py`, `collect_reports.py`, `check_notes.py`. Run with `uv run`.

## Tests
```
uv run --with pytest pytest tests/
```
