"""Chapter splitting preserves page headings and refuses an incomplete map."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import split_chapters  # noqa: E402

EXTRACTION = """# P text extraction

## Page 1

alpha

## Page 2

beta

## Page 3

gamma
"""


def make_part(tmp_path, chapter_rows):
    """Return a part folder with an extraction and a chapter map."""
    part = tmp_path / "P"
    part.mkdir()
    extraction = part / "text_extraction.md"
    extraction.write_text(EXTRACTION)
    (part / "P.pdf").write_text("")
    chapters = part / "chapters.tsv"
    chapters.write_text("file\tstart_page\tend_page\ttitle\n" + chapter_rows)
    return part, extraction, chapters


def test_split_writes_chapters_and_index(tmp_path):
    """Each chapter keeps its own pages and the index links every chapter."""
    part, extraction, chapters = make_part(
        tmp_path,
        "00_front-matter.md\t1\t1\tFront matter\n"
        "01_body.md\t2\t3\t1 Body\n",
    )

    split_chapters.main(extraction, chapters, None, None, True)

    index = extraction.read_text()
    assert "[00_front-matter.md](text/00_front-matter.md)" in index
    assert "[01_body.md](text/01_body.md)" in index
    assert "| 1 Body | 2-3 |" in index

    front = (part / "text/00_front-matter.md").read_text()
    body = (part / "text/01_body.md").read_text()
    assert front.startswith("# Front matter\n")
    assert "## Page 1" in front
    assert "## Page 2" not in front
    assert body.startswith("# 1 Body\n")
    assert "## Page 2" in body
    assert "## Page 3" in body
    assert "## Page 1" not in body


def test_gap_in_chapter_map_is_refused(tmp_path):
    """A map that skips page 1 must fail before anything is written."""
    _, extraction, chapters = make_part(
        tmp_path,
        "01_body.md\t2\t3\t1 Body\n",
    )

    with pytest.raises(SystemExit):
        split_chapters.main(extraction, chapters, None, None, True)


def test_split_page_heading_is_not_lost(tmp_path):
    """The chapter files together hold every original page heading."""
    part, extraction, chapters = make_part(
        tmp_path,
        "00_a.md\t1\t1\tA\n"
        "01_b.md\t2\t2\tB\n"
        "02_c.md\t3\t3\tC\n",
    )

    split_chapters.main(extraction, chapters, None, None, True)

    headings = []
    for path in sorted((part / "text").glob("*.md")):
        headings.extend(
            line for line in path.read_text().splitlines() if line.startswith("## Page ")
        )
    assert headings == ["## Page 1", "## Page 2", "## Page 3"]
