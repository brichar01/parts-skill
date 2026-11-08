"""The mechanical cleaner preserves pages and fences layout tables."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import clean_extraction  # noqa: E402

RAW = """# 1 Test

Source: [P.pdf](../P.pdf#page=1) · pages 1-1.

## Page 1

1 Test

   This is a
   wrapped line.

    Symbol        Value
    A             1
    B             2

4490_483 v1.3     1
"""


def test_clean_preserves_page_and_joins_prose():
    """The page heading stays, prose joins, and the footer goes."""
    cleaned, stats = clean_extraction.clean(RAW, "1 Test")

    assert cleaned.startswith("# 1 Test\n")
    assert "## Page 1" in cleaned
    assert "This is a wrapped line." in cleaned
    assert "4490_483 v1.3" not in cleaned
    assert "```text" in cleaned
    assert "    Symbol        Value" in cleaned
    assert stats["fenced"] == 1


def test_clean_promotes_section_headings():
    """A numbered section heading becomes Markdown."""
    raw = """# 1 Test

## Page 1

1 Test

   2.1 Detail
   Text.
"""
    cleaned, _ = clean_extraction.clean(raw, "1 Test")
    assert "### 2.1 Detail" in cleaned
    assert "#### 2.1.1" not in cleaned


def test_clean_keeps_every_page_heading():
    """Page headings are never dropped or renumbered."""
    raw = """# 1 Test

## Page 1

one

## Page 2

two

## Page 3

three
"""
    cleaned, _ = clean_extraction.clean(raw, "1 Test")
    assert [line for line in cleaned.splitlines() if line.startswith("## Page ")] == [
        "## Page 1",
        "## Page 2",
        "## Page 3",
    ]
