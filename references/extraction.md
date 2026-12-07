# Extraction reference

All scripts are run with `uv run <skill>/scripts/<name>.py` (dependencies are declared in the
files). They write `<raw>/<slug>/<slug>.md` with one `## p<N>` heading and one fenced text block
per page, and print a quality summary to paste into the extraction report. `--raw-dir` or
`--vault` set the output; `--root` sets the project root used for the relative source path.

## Choose the method

| Source | How to tell | Script |
|---|---|---|
| PDF with a text layer (Word export, ABBYY layer, slides) | `pdffonts file.pdf` lists fonts; `pdftotext -f 20 -l 20 file.pdf -` prints real text | `extract_pdf.py` |
| Scanned PDF, images only | `pdffonts` empty; `pdfimages -list` shows one image per page | `extract_ocr_pdf.py` (Apple Vision, macOS) |
| Photos of pages (HEIC, JPEG) | a folder of photos | `extract_ocr_images.py` |
| Tables, norms, keys, any number that goes into data files | any of the above | transcription from the page image, see `tables-and-numbers.md` |

A text layer can be bad (ABBYY layer with letter-spaced headings, broken encoding). Read 20 pages
spread over the book before trusting it; if it is unusable, OCR the page images instead.

## Text layer: `extract_pdf.py`
```
uv run scripts/extract_pdf.py <pdf> <slug> "<title>" [--page-offset K] [--pages A-B]
      [--anchor s] [--split chapters.tsv] [--png [--dpi 100]] [--strip-soft-hyphens]
```
- `pdftotext -layout` is the text (keeps table columns). pypdf extracts the same page again; both
  are compared as multisets of non-space characters. Pages below 0.995 are listed: read them
  against the page image (`pdftoppm -r 150 -png -f N -l N file.pdf out`).
- `--split` writes one raw file per chapter (TSV `file-slug, title, first, last` in PDF pages) for
  books too large for one file; pages outside every chapter are reported.
- `--anchor s` for slide decks: `## s<N>`; add `--png` and read diagrams from the images.
- `--strip-soft-hyphens` for ABBYY layers: thousands of U+00AD inside words make grep miss them.
  The summary reports their count.

## Scan: `extract_ocr_pdf.py`
```
uv run scripts/extract_ocr_pdf.py <pdf> <slug> "<title>" [--page-offset K] [--pages A-B]
      [--langs ru-RU,en-US] [--no-correct] [--rotate 5-8:270] [--dpi 200] [--columns 2] [--chunk 20]
```
- Renders and recognises pages in batches; every page's OCR is cached, so an interrupted run
  resumes with the same command. The raw file is written at the end from the cache.
- Always run `--pages` on a sample of 10-20 pages first: check the offset, columns, rotation,
  language. Then start the full run in the background (about 1-2 s per page at 200 dpi).
- `--columns 2` reads two-column pages column by column; pages without a clear gutter keep the
  layout of lines. Check on a sample whether it helps.
- `--rotate PAGES:DEG` for landscape tables and forms; check the result: a page turned the wrong
  way still gives text, in the wrong line order.
- `--dpi 300` for small print and tables.
- The summary lists pages with more than 20 % low-confidence lines: read them on the image.

## Photos: `extract_ocr_images.py`
```
uv run scripts/extract_ocr_images.py <photo-dir | photos...> <slug> "<title>" [--langs ...]
      [--no-correct] [--columns 2] [--pages overrides.txt]
```
- The printed page number is read from the photo (digit-only box within 3 lines of the top or
  bottom). Photos without one get `## img<STEM>`. The `.pages.tsv` lists photo, page,
  low-confidence share, and where the number came from.
- The summary lists missing printed pages between photos and repeated numbers. Missing pages are
  either not photographed (say so in the report) or misread numbers (fix with `--pages`, lines
  `IMG_1234 57`).

## Page numbers and offset
Anchor = printed page = PDF page + offset. The offset is found on the sample and then checked
over the whole book: every script prints an offset check from running headers and footers.
- "N of M pages carry the anchor's number" close to M: the offset holds.
- The most common difference printed - PDF tells the offset. A scan of a photographed book can
  also carry a stamped PDF page number: then `+0` appears on every page next to the real offset.
- A run of disagreeing pages means the offset changes (inserted plates, missing pages, front
  matter with roman numerals). Split the extraction with `--pages` and different offsets, or
  write a table of offsets into the extraction report. Spot-check 5 pages spread over the book
  (start, 20 %, half, 80 %, end) by reading the header in the raw text.

## Known traps
- **Languages Vision lacks** (Latvian, Lithuanian, Estonian and others): use the closest supported
  languages with the same diacritics plus English (for Latvian: `cs-CZ,pl-PL,en-US`) and
  `--no-correct`. Long vowels and some consonant marks are still lost: every quote and term in
  such a language is checked against the image.
- **Tables**: OCR mixes columns, empty cells shift values, single digits vanish. Never take
  numbers for data files from OCR. Multi-column tables from a text layer can be mixed too.
- **Figures and diagrams** are not extracted: only captions or fragments remain. Notes say what is
  missing; add `--png` if the figures matter.
- **Letter-spaced headings** in ABBYY layers ("Т е о р и я"): grep for headings fails; find
  chapters by page numbers from the table of contents.
- **Chapter numbers in the table of contents** differ from the real start pages by 1-2 pages: give
  compilers ranges with a margin and let them find the boundaries in the text.
- **Paths**: the source path in the raw header is relative to the project root when the file is
  inside it, else absolute. Keep licensed PDFs out of git; raw extractions can be committed if
  the repository is private and the licence allows it.

## Extraction report
One file per source or batch, in the project's meta folder: a table with slug, file, pages,
method and options, anchor rule, the script summary (empty and short pages, character match or
low confidence, offset check), and known problems (figures, tables, rotated pages, missing pages).
Add the source to the source register. Bad pages from the report go into every compile brief
that covers them.

## Example runs (anonymised)
| Source | Command options | Outcome |
|---|---|---|
| English manual, 255 pages, two-column scan | `extract_ocr_pdf.py --page-offset -14 --langs en-US --columns 2` | text read column by column; tables and rotated profile figures unusable, numbers from images |
| Russian technical manual, photos of pages inside a PDF | `extract_ocr_pdf.py --page-offset 4` | text fine; a stamped PDF number in the footer next to the printed header number |
| Russian book, 882-page scan | `extract_ocr_pdf.py --langs ru-RU,en-US --page-offset -1`, run in background first | 6 short pages, 2 with low confidence; offset checked at 5 points |
| Latvian forms, scan with landscape pages | `extract_ocr_pdf.py --langs cs-CZ,pl-PL,en-US --no-correct --rotate 5-8:270 --dpi 300` | diacritics partly lost, one sheet upside down after rotation |
| Latvian manual, 122 phone photos | `extract_ocr_images.py --langs cs-CZ,pl-PL,en-US --no-correct --columns 2` | page numbers from photos, one set by hand; tables transcribed from photos |
| 1066-page book with an ABBYY layer | `extract_pdf.py --page-offset -1 --strip-soft-hyphens` | 14.8 thousand soft hyphens, letter-spaced headings |
| Word-exported handouts | `extract_pdf.py` | full character match |
