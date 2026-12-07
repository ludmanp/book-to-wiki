# Tables and numbers

Numbers that something will compute with (norms, keys, scoring tables, coefficients) never come
from OCR or from a mixed text-layer table. OCR of printed grids missed 36-65 % of the digits on a
page in practice. Numbers are transcribed from the page image into CSV, OCR serves only as a
recall check, and data files are built from the transcription by a script, never by hand.

## Procedure
1. **Images.** Render the pages at 300 dpi (`pdftoppm -r 300 -png -f N -l N`). Crop large tables
   into halves or quarters so each crop is readable; keep the axis or the row labels on every crop
   (paste a copy of the axis strip next to the far half of a wide grid). Deskew sheared scans
   before cropping (rows slope while vertical lines stay vertical: shear, not rotation).
2. **Transcription format.** One CSV row per printed cell or row, with columns that locate it
   (`table, page, row, column`) and the value exactly as printed (ranges as "14-15", "<50" as
   text). A reader flags doubtful cells in an `unsure` column instead of guessing.
3. **Two independent readings** by two agents, preferably of different models, neither sees the
   other's files. Compare: `uv run scripts/compare_transcriptions.py A B --key table,page,row,column --ignore unsure`.
   Every difference is re-read on the image by a third reader or by hand. Do not average.
4. **Invariants**, computed independently of the readers, for every column: monotone where it
   must be, no gaps or overlaps of ranges, the extreme values where the format puts them, totals
   that must match (for example: number of items x maximum item score = maximum raw score).
5. **Recomputation** where the book prints the rule: a standard score from printed mean and SD
   (allow for the rounding of the printed mean and SD), a weighted sum, a worked example in the
   text recomputed from the transcribed tables.
6. **Recall against OCR**: each transcribed number is looked up in the OCR text of its page. A low
   share means OCR is weak, not that the transcription is wrong; numbers present in OCR but
   missing in the transcription are worth a look.
7. **Errata.** A cell that fails a check, is re-read and confirmed as printed is kept as printed
   and listed in the section's errata file (id, table, cell, printed, expected, note). The domain
   expert decides what the application uses. The agent only proposes.

## Reader brief (adapt per table)
- Transcribe every printed number with its row and column read across to the labels.
- Numbers on a dashed or bold line belong to the row printed on that line; check where the line
  really runs on this sheet: layouts differ between forms of the same publisher.
- Record only printed values; leave empty cells empty; mark doubt in `unsure`.
- Ignore columns not in scope (name them).
- Write one CSV per crop with the given header; do not read any other reader's files.

A wrong instruction (for example "the top row is always the maximum") makes both readers agree
on the same error. When readers disagree on a whole sheet by a constant shift, re-check the
instruction against the image before blaming a reader.

## Residual risk
State it in the extraction report: which cells could still be wrong (a misread value that every
check accepts) and how much it would change a result.
