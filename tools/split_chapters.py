"""Split a page-numbered text extraction into one file per chapter.

The extraction must use `## Page N` headings. The chapter map is a tab-separated file with
the columns `file`, `start_page`, `end_page` and `title`. Every page from 1 to the last page
must be covered exactly once and in order, so a chapter file can never silently lose a page.

With `--replace`, the input extraction is replaced by an index that links to the chapter
files. Each chapter file keeps its original `## Page N` headings. Without `--replace`, the
index is written as `<out-dir>/index.md`.

This tool only moves text around. It never changes a page heading or a page number.
"""

import argparse
import csv
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

PAGE = re.compile(r"^## Page (\d+)\s*$", re.MULTILINE)
COLUMNS = ("file", "start_page", "end_page", "title")


@dataclass(frozen=True)
class Chapter:
    """One chapter file and the PDF pages it holds."""

    file: str
    start: int
    end: int
    title: str


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("extraction", type=Path, help="Text extraction with `## Page N` headings")
    parser.add_argument("chapters", type=Path, help="Tab-separated chapter map")
    parser.add_argument("--out-dir", type=Path, help="Chapter directory, default <part>/text")
    parser.add_argument("--pdf", type=str, help="PDF path for links, default <extraction-parent>/<part>.pdf")
    parser.add_argument("--replace", action="store_true", help="Replace the extraction with an index")
    return parser.parse_args()


def split_pages(text):
    """Return {page number: full `## Page N` section} for `text`."""
    matches = list(PAGE.finditer(text))
    if not matches:
        raise SystemExit("no `## Page N` headings found")
    pages = {}
    for index, match in enumerate(matches):
        number = int(match.group(1))
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        pages[number] = text[match.start():end]
    numbers = sorted(pages)
    if numbers != list(range(1, numbers[-1] + 1)):
        missing = sorted(set(range(1, numbers[-1] + 1)) - set(numbers))
        raise SystemExit(f"page headings are not contiguous; missing {missing[:20]}")
    return pages


def read_chapters(path):
    """Return the validated chapter rows in `path`."""
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        missing = [name for name in COLUMNS if name not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit(f"{path}: missing column(s) {', '.join(missing)}")
        chapters = []
        for row in reader:
            name = row["file"].strip()
            if not name or Path(name).name != name or not name.endswith(".md"):
                raise SystemExit(f"{path}: bad chapter file name {name!r}")
            try:
                start = int(row["start_page"])
                end = int(row["end_page"])
            except ValueError as error:
                raise SystemExit(f"{path}: bad page number in {row!r}") from error
            if start > end:
                raise SystemExit(f"{path}: {name} starts after it ends")
            chapters.append(Chapter(name, start, end, row["title"].strip()))
    if not chapters:
        raise SystemExit(f"{path}: no chapters")
    return chapters


def check_coverage(chapters, pages):
    """Fail when the chapter rows do not cover every page exactly once, in order."""
    expected = 1
    for chapter in chapters:
        if chapter.start != expected:
            raise SystemExit(
                f"{chapter.file}: starts at page {chapter.start}, expected {expected}"
            )
        if chapter.end > max(pages):
            raise SystemExit(f"{chapter.file}: page {chapter.end} is past page {max(pages)}")
        expected = chapter.end + 1
    if expected - 1 != max(pages):
        raise SystemExit(f"chapter map ends at page {expected - 1}, extraction has {max(pages)}")


def chapter_text(chapter, pages, pdf_name, pdf_link):
    """Return the text of one chapter file."""
    body = "".join(pages[number] for number in range(chapter.start, chapter.end + 1))
    source = f"Source: [{pdf_name}]({pdf_link}#page={chapter.start})"
    return f"# {chapter.title}\n\n{source} · pages {chapter.start}-{chapter.end}.\n\n{body}"


def index_text(part, chapters, pdf_name, out_dir, index_dir):
    """Return the index that replaces the monolithic extraction."""
    lines = [
        f"# {part} text extraction",
        "",
        f"Source: [{pdf_name}]({pdf_name})",
        "",
        "Split by chapter. Each chapter file keeps the original PDF page numbers.",
        "",
        "| Chapter | Pages | File |",
        "|---|---|---|",
    ]
    for chapter in chapters:
        target = Path(os.path.relpath(out_dir / chapter.file, index_dir)).as_posix()
        lines.append(f"| {chapter.title} | {chapter.start}-{chapter.end} | [{chapter.file}]({target}) |")
    return "\n".join(lines) + "\n"


def main(extraction, chapters_path, out_dir, pdf_name, replace):
    """Split `extraction` into chapter files and write the index."""
    part = extraction.parent.name
    out_dir = out_dir or extraction.parent / "text"
    pdf_path = Path(pdf_name) if pdf_name else extraction.parent / f"{part}.pdf"
    if not pdf_path.is_absolute():
        pdf_path = Path.cwd() / pdf_path
    pdf_path = pdf_path.resolve()
    pdf_name = pdf_path.name
    pdf_link = Path(os.path.relpath(pdf_path, out_dir.resolve())).as_posix()
    if " " in pdf_link:
        pdf_link = pdf_link.replace(" ", "%20")

    text = extraction.read_text()
    pages = split_pages(text)
    chapters = read_chapters(chapters_path)
    check_coverage(chapters, pages)

    out_dir.mkdir(parents=True, exist_ok=True)
    for chapter in chapters:
        target = out_dir / chapter.file
        target.write_text(chapter_text(chapter, pages, pdf_name, pdf_link))
        print(f"{target}: pages {chapter.start}-{chapter.end}")

    index = index_text(part, chapters, pdf_name, out_dir, extraction.parent)
    if replace:
        extraction.write_text(index)
        print(f"{extraction}: index")
    else:
        (out_dir / "index.md").write_text(index)
        print(f"{out_dir / 'index.md'}: index")


if __name__ == "__main__":
    arguments = parse_args()
    main(
        arguments.extraction, arguments.chapters, arguments.out_dir,
        arguments.pdf, arguments.replace,
    )
    sys.exit(0)
