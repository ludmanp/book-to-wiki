# Report format

Every compiling subagent returns exactly this structure (section titles in English, content in
any language). `scripts/collect_reports.py` parses it; a missing section is an error.

```markdown
# Report: <group-id>

## Files
- <path relative to the vault> | created
- <path> | extended: <what was added>

## Coverage
| Section | Pages | Result |
|---|---|---|
| <number and title as in the book> | <first-last> | [[Note-A]], [[Note-B]] |
| <section> | <pages> | not compiled: <reason: preface, bibliography, index, figure only, duplicate of [[Note]]> |

## Additions to other notes
### [[Target-note]]
- <text to add, with (p. N)> | source: [[raw/<slug>/<slug>#p<N>]]

## Glossary
| Term | Translation | Page |
|---|---|---|
| <term in the source language> | <term in the note language> | <N> |

## Open questions
- <what the book does not answer, or what contradicts another book> (p. N)

## Bad pages
- p<N>: <what is wrong: empty, OCR garbage, mixed table, figure without text>
```

Rules:
- Coverage lists every section of the assigned pages, including the ones not compiled.
- "none" as the only bullet for an empty list section.
- The chapter boundaries actually found go into the Coverage rows' pages.
