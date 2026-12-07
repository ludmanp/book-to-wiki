# Common brief for compiling subagents

Fill the placeholders from the project profile and save the result as one file (for example
`<scratch>/brief-common.md`). Every group brief points to it; it is not repeated inside them.

```markdown
# Compiling notes from <book title> into <vault>

You turn pages of a book, already extracted into raw text, into atomic notes of an Obsidian
vault. Read first: <vault>/CLAUDE.md (vault rules), <template path> (note template),
<one finished note path> (example of the expected result).

## Source
- Raw text: <vault>/raw/<slug>/<slug>.md, one heading `## p<N>` per printed page.
- Page images, when the text is unclear or for any number: `pdftoppm -r 150 -png -f <N+K> -l <N+K> "<pdf>" <scratch>/p`
  (PDF page = printed page <minus offset>).
- Bad pages (empty, low OCR confidence, mixed tables): <list from the extraction report>.

## Rules
1. Only what the book says. Every statement rests on a page: list the page anchors in `sources:`
   as "[[raw/<slug>/<slug>#p<N>]]", and cite "(p. N)" in the text where a claim needs it. A page
   cited in the text must be in `sources:`.
2. What the book does not say is written as "<the project's phrase for 'not described in the
   source'>" and goes to Open questions in your report. Do not complete it from general
   knowledge, other books, or names of instruments, scales or authors you remember.
3. Numbers, names of instruments, quotations and terms are copied from the page and checked on
   the image when the raw text is doubtful. A transposed number is the most common error found in review.
4. Worksheets, forms, exercises and long passages are retold, not copied.
5. Note size <min-max> words; language <language>; terms of <other language> in brackets at first
   mention and in your Glossary table.
6. Frontmatter per template; `status: draft`; `updated: <date>`.
7. <project style rules, e.g. punctuation bans>.

## Scope
- Write only the files listed in your group brief, with exactly those names. Link to other notes
  by the names listed there; do not create them.
- Do not edit any other file: no hubs, glossary, other notes, raw files, data files. No scripts
  or bulk edits (sed, find -exec, loops) on files outside your list.
- Material that belongs in a note you do not own goes to "Additions to other notes" in your report.
- If a planned note turns out to have no material, or two planned notes are one concept, say so
  in Coverage instead of inventing content or a new name.

## Report
Return the report in the format of <path to report-format.md>, as your final message and as
<scratch>/reports/<group-id>.md.
```
