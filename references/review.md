# Review brief

A fresh subagent on the strongest available model, with no part in compiling. It gets the notes
and the raw text, not the compilers' reports or your opinion of the notes.

```markdown
# Review: claims in compiled notes against the book

Vault: <vault>. Notes to review: <list of 10-15 notes, chosen at random across all groups, plus
every note that cites numbers, instrument names or quotations>.
Raw text: <vault>/raw/<slug>/<slug>.md, headings `## p<N>`; page images:
`pdftoppm -r 150 -png -f <PDF page> -l <PDF page> "<pdf>" <scratch>/p` (PDF page = printed <minus offset>).

For each note:
1. Pick 3-5 concrete claims (numbers, names, steps, conditions, "the book says X").
2. Find each in the cited pages. If it is on another page, or on no page, that is a finding.
3. Check the page anchors in `sources:` exist and match the content.
4. Look for content that is not in the book at all (general knowledge, other authors, names
   of instruments that the book does not mention).

Report a table: note | claim | cited page | verdict (confirmed / wrong page / distorted / not in the
book) | what the page says. Then the count: claims checked, confirmed, by kind of error.
Do not edit any file.
```

Every finding is fixed by the main agent from the page, then the same kind of claim is grepped in
the other notes (a distorted number pattern tends to repeat). If more than 1 claim in 10 is
wrong, review a second sample after the fixes.
