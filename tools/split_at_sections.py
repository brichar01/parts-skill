"""Split one cleaned chapter file at its `### N.N` section headings.

Each output file gets a top-level title, a source link and the page range for the section.
Page headings are kept exactly once across the section files. A section that starts in the
middle of a page keeps the preceding page content in the previous section file, so no page
is split in two.
"""

import argparse
import re
import sys
from pathlib import Path

SECTION = re.compile(r"^### (\d+)\.(\d+)\s+(.+)$")
PAGE = re.compile(r"^## Page (\d+)\s*$")


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path, help="Cleaned chapter file")
    parser.add_argument("--out-dir", type=Path, required=True, help="Directory for section files")
    parser.add_argument("--prefix", required=True, help="File prefix, usually the chapter number")
    parser.add_argument("--pdf", required=True, help="PDF name for source links")
    parser.add_argument(
        "--name", action="append", default=[], metavar="N.N=SLUG",
        help="Custom file slug; repeatable",
    )
    return parser.parse_args()


def slug(text):
    """Return a lower-case hyphenated slug."""
    text = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return re.sub(r"-{2,}", "-", text)


def main(source, out_dir, prefix, pdf, names):
    """Split `source` and write the section files."""
    lines = source.read_text().splitlines()
    headings = []
    for index, line in enumerate(lines):
        match = SECTION.match(line)
        if match:
            headings.append((index, int(match.group(1)), int(match.group(2)), match.group(3).strip()))
    if not headings:
        raise SystemExit("no `### N.N` headings found")

    custom = dict(item.split("=", 1) for item in names)
    out_dir.mkdir(parents=True, exist_ok=True)

    page = None
    starts = {}
    heading_at = {index: (chapter, section) for index, chapter, section, _ in headings}
    for index, line in enumerate(lines):
        match = PAGE.match(line)
        if match:
            page = int(match.group(1))
        if index in heading_at:
            starts[heading_at[index]] = page

    first = headings[0][0]
    preamble = [
        line for line in lines[:first]
        if not line.startswith("# ") and not line.startswith("Source:")
    ]

    for position, (index, chapter, section, title) in enumerate(headings):
        end = headings[position + 1][0] if position + 1 < len(headings) else len(lines)
        body = lines[index + 1:end]
        if position == 0:
            body = preamble + body
        while body and not body[0].strip():
            body.pop(0)
        pages = [int(PAGE.match(line).group(1)) for line in body if PAGE.match(line)]
        start_page = starts[(chapter, section)]
        end_page = pages[-1] if pages else start_page
        number = f"{chapter}-{section:02d}"
        stem = custom.get(f"{chapter}.{section}", slug(title))
        path = out_dir / f"{prefix}-{section:02d}_{stem}.md"
        header = [
            f"# {chapter}.{section} {title}",
            "",
            f"Source: [{pdf}](../{pdf}#page={start_page}) · pages {start_page}-{end_page}.",
            "",
        ]
        path.write_text("\n".join(header + body).rstrip() + "\n")
        print(f"{path}: pages {start_page}-{end_page}")


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.source, arguments.out_dir, arguments.prefix, arguments.pdf, arguments.name)
    sys.exit(0)
