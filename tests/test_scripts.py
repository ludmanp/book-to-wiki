"""Tests for the checking scripts on small fixture vaults. Run: uv run --with pytest pytest tests/"""
import subprocess
import sys
from pathlib import Path

S = Path(__file__).resolve().parent.parent / "scripts"


def run(script, *args):
    return subprocess.run([sys.executable, str(S / script), *map(str, args)], capture_output=True, text=True)


def note(path: Path, fm: str, body: str = "Text " * 210):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{fm}\n---\n# T\n\n{body}\n", encoding="utf-8")


def vault(tmp: Path) -> Path:
    v = tmp / "wiki"
    (v / "raw/book").mkdir(parents=True)
    (v / "raw/book/book.md").write_text("# Book\n\n## p10\n\n## p11\n\n## p12\n", encoding="utf-8")
    (v / "raw/other").mkdir(parents=True)
    (v / "raw/other/other.md").write_text("# Other\n\n## p5\n", encoding="utf-8")
    return v


def test_fix_adds_page_when_one_book(tmp_path):
    v = vault(tmp_path)
    note(v / "n/A.md", 'type: concept\nstatus: draft\nsources:\n  - "[[raw/book/book#p10]]"\nupdated: 2026-01-01',
         "Text " * 210 + "claim (p. 11), range (pp. 12-14).")
    r = run("check_notes.py", v, "--fix")
    assert r.returncode == 0, r.stdout
    assert "[[raw/book/book#p11]]" in (v / "n/A.md").read_text()
    assert "[[raw/book/book#p12]]" in (v / "n/A.md").read_text()  # range 12-14: first page the raw file has


def test_ambiguous_book_not_fixed(tmp_path):
    v = vault(tmp_path)
    note(v / "n/A.md", 'type: concept\nstatus: draft\nsources:\n  - "[[raw/book/book#p10]]"\n  - "[[raw/other/other#p5]]"\nupdated: 2026-01-01',
         "Text " * 210 + "claim (p. 11).")
    r = run("check_notes.py", v, "--fix")
    assert r.returncode == 1
    assert "add by hand" in r.stdout



def test_fix_finds_chapter_of_one_book(tmp_path):
    v = vault(tmp_path)
    (v / "raw/split").mkdir(parents=True)
    (v / "raw/split/01-intro.md").write_text("# Intro\n\n## p1\n\n## p2\n", encoding="utf-8")
    (v / "raw/split/02-method.md").write_text("# Method\n\n## p3\n", encoding="utf-8")
    (v / "raw/split/03-results.md").write_text("# Results\n\n## p4\n", encoding="utf-8")
    note(v / "n/A.md", 'type: concept\nstatus: draft\nsources:\n  - "[[raw/split/01-intro#p1]]"\n'
         '  - "[[raw/split/02-method#p3]]"\nupdated: 2026-01-01', "Text " * 210 + "a (p. 2), b (p. 4).")
    r = run("check_notes.py", v, "--fix")
    assert r.returncode == 0, r.stdout
    t = (v / "n/A.md").read_text()
    assert "[[raw/split/01-intro#p2]]" in t
    assert "[[raw/split/03-results#p4]]" in t  # chapter not yet in sources


def test_pointer_note_without_sources_not_page_checked(tmp_path):
    v = vault(tmp_path)
    note(v / "n/Log.md", "type: meta\nstatus: draft\nsources: []\nupdated: 2026-01-01", "Text " * 210 + "see (p. 11).")
    note(v / "n/C.md", "type: concept\nstatus: draft\nsources: []\nupdated: 2026-01-01", "Text " * 210 + "claim (p. 11).")
    r = run("check_notes.py", v)
    assert "n/Log.md: pages cited" not in r.stdout
    assert "n/C.md: pages cited in text but not in sources: [11] (no raw file in sources" in r.stdout

def test_see_also_symmetry_and_punctuation(tmp_path):
    v = vault(tmp_path)
    note(v / "n/A.md", "type: concept\nstatus: draft\nsources: []\nupdated: 2026-01-01\nsee_also: [B]")
    note(v / "n/B.md", "type: concept\nstatus: draft\nsources: []\nupdated: 2026-01-01", "Text " * 210 + "see [[A]]., done " + chr(0x2014) + " x")
    r = run("check_notes.py", v)
    assert "A: see_also B, but B does not list A" in r.stdout
    assert "en/em dash" in r.stdout and "after link appending" in r.stdout


def test_links_and_frontmatter(tmp_path):
    v = vault(tmp_path)
    note(v / "n/A.md", "type: concept\nstatus: draft\nupdated: 2026-01-01", "Text " * 210 + "[[Missing]] [[raw/book/book#p99]]")
    r = run("check_notes.py", v)
    assert "frontmatter missing ['sources']" in r.stdout
    assert "[[Missing]] unresolved" in r.stdout
    assert "anchor #p99 not found" in r.stdout


REPORT = """# Report: ch1
## Files
- n/A.md | created
## Coverage
| Section | Pages | Result |
|---|---|---|
| 1. Intro | 1-3 | not compiled: preface |
| 2. Theory | 4-9 | [[A]] |
## Additions to other notes
### [[B]]
- B is also used for X (p. 5)
## Glossary
| Term | Translation | Page |
|---|---|---|
| term | термин | 5 |
## Open questions
- What is Y? (p. 6)
## Bad pages
- none
"""


def test_collect_reports(tmp_path):
    v = vault(tmp_path)
    note(v / "n/A.md", "type: concept\nstatus: draft\nsources: []\nupdated: 2026-01-01")
    (tmp_path / "r1.md").write_text(REPORT, encoding="utf-8")
    (tmp_path / "r2.md").write_text(REPORT.replace("ch1", "ch2").replace("термин", "срок").replace("n/A.md", "n/C.md"), encoding="utf-8")
    hub = tmp_path / "hub.md"
    hub.write_text("[[A]] [[D]]", encoding="utf-8")
    r = run("collect_reports.py", tmp_path / "r1.md", tmp_path / "r2.md", "--vault", v, "--planned", hub)
    assert r.returncode == 1  # n/C.md does not exist
    assert "listed file n/C.md does not exist" in r.stdout
    assert "planned notes without a file: ['D']" in r.stdout
    assert "created notes not in the plan: ['C']" in r.stdout
    assert "| term | срок | 5 | r2 | yes |" in r.stdout
    assert "### B" in r.stdout and r.stdout.count("B is also used for X") == 2


def test_compare_transcriptions(tmp_path):
    (tmp_path / "a.csv").write_text("table,row,value,note\nT1,1,5,x\nT1,2,6,\n", encoding="utf-8")
    (tmp_path / "b.csv").write_text("table,row,value,note\nT1,1,5,y\nT1,2,7,\nT1,3,8,\n", encoding="utf-8")
    r = run("compare_transcriptions.py", tmp_path / "a.csv", tmp_path / "b.csv", "--key", "table,row", "--ignore", "note")
    assert r.returncode == 1
    assert "value: A='6' B='7'" in r.stdout and "only in B" in r.stdout
    assert "2 cells compared" in r.stdout
