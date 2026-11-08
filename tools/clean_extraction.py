"""Conservatively clean a page-numbered datasheet extraction in place.

The pass removes repeated page furniture, promotes numbered headings, strips prose indentation,
and fences layout tables that cannot be converted mechanically. It never drops a non-furniture
line and never changes a `## Page N` heading. Convert the important fenced tables to Markdown by
hand afterwards.
"""

import argparse
import re
import sys
from pathlib import Path

PAGE = re.compile(r"^## Page \d+\s*$")
HEADING = re.compile(r"^(\d+(?:\.\d+)*)\s+([A-Z].*)$")
TABLE_GAP = re.compile(r"\S {2,}\S")
FURNITURE = (
    re.compile(r"^\s*4490_483 v1\.3\s+(?:\d+|[ivxlcdm]+)\s*$", re.IGNORECASE),
    re.compile(r"^\s*(Core Components|System features|Hardware and layout|"
               r"Ordering information|Recommended operating conditions|"
               r"Absolute maximum ratings|Product overview|Application|nPM1300)\s*$"),
)
CAPTION = ("Figure ", "Table ", "Note:", "•", "- ")


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path, help="Chapter files to clean in place")
    return parser.parse_args()


def table_start(line):
    """Return True when `line` starts a layout table row."""
    text = line.strip()
    if not text or text.startswith(("#", "```", "|")):
        return False
    if text.startswith(CAPTION):
        return False
    return bool(TABLE_GAP.search(text))


def table_continuation(line):
    """Return True when `line` can continue a table cell or row."""
    if not line.strip() or line.lstrip().startswith(("#", "```", "|")):
        return False
    if line.strip().startswith(CAPTION):
        return False
    return len(line) - len(line.lstrip()) >= 4


def promote(line, chapter_title):
    """Return a promoted heading, an empty string for a duplicate title, or None."""
    text = line.strip()
    match = HEADING.match(text)
    if not match or TABLE_GAP.search(text):
        return None
    number, title = match.groups()
    if text == chapter_title:
        return ""
    prefix = "###" if number.count(".") <= 1 else "####"
    return f"{prefix} {number} {title}"


def join_paragraphs(lines):
    """Join consecutive prose lines, keeping fences, headings, lists and captions apart."""
    result = []
    paragraph = []
    in_fence = False

    def flush():
        if paragraph:
            result.append(" ".join(paragraph))
            paragraph.clear()

    for line in lines:
        if line.startswith("```"):
            flush()
            result.append(line)
            in_fence = not in_fence
            continue
        if in_fence or not line:
            flush()
            result.append(line)
            continue
        text = line.strip()
        if text.startswith(("#", "Figure ", "Table ", "•", "- ")):
            flush()
            result.append(line)
            continue
        if text.startswith("Note:"):
            flush()
        paragraph.append(text)
    flush()
    return result


def clean(text, chapter_title):
    """Return (cleaned text, stats)."""
    stats = {"removed": 0, "promoted": 0, "stripped": 0, "fenced": 0}
    lines = []
    for line in text.splitlines():
        if any(pattern.match(line) for pattern in FURNITURE):
            stats["removed"] += 1
            continue
        lines.append(line.rstrip())

    second = []
    block = []

    def flush():
        if not block:
            return
        if len(block) > 1:
            second.append("```text")
            second.extend(block)
            second.append("```")
            stats["fenced"] += 1
        else:
            second.extend(block)
        block.clear()

    for line in lines:
        if table_start(line) or (block and table_continuation(line)):
            block.append(line)
            continue
        flush()
        if PAGE.match(line):
            second.append(line)
            continue
        heading = promote(line, chapter_title)
        if heading is not None:
            stats["promoted"] += bool(heading)
            stats["removed"] += not heading
            if heading:
                second.append(heading)
            continue
        stripped = line.strip()
        stats["stripped"] += stripped != line
        second.append(stripped)
    flush()

    if chapter_title != "Front matter":
        second = join_paragraphs(second)

    collapsed = []
    for line in second:
        if line or not collapsed or collapsed[-1]:
            collapsed.append(line)
    while collapsed and not collapsed[-1]:
        collapsed.pop()
    return "\n".join(collapsed) + "\n", stats


def main(files):
    """Clean each file in place and print its statistics."""
    for path in files:
        text = path.read_text()
        chapter_title = ""
        for line in text.splitlines():
            if line.startswith("# "):
                chapter_title = line[2:].strip()
                break
        cleaned, stats = clean(text, chapter_title)
        path.write_text(cleaned)
        print(
            f"{path}: removed {stats['removed']}, promoted {stats['promoted']}, "
            f"stripped {stats['stripped']}, fenced {stats['fenced']}"
        )


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.files)
    sys.exit(0)
