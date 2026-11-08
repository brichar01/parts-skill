"""Remove fenced layout blocks from selected pages of a split extraction.

Use this on pages where the only content is the floating text of a drawing. Headings,
prose and figure captions stay; the `text` fences go. Page headings are never changed.
"""

import argparse
import re
import sys
from pathlib import Path

PAGE = re.compile(r"^## Page (\d+)\s*$", re.MULTILINE)


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", type=Path, help="Chapter file")
    parser.add_argument("--pages", required=True, help="Page range such as 161-164")
    return parser.parse_args()


def parse_pages(value):
    """Return the page numbers in `value`."""
    if "-" in value:
        first, last = value.split("-", 1)
        return set(range(int(first), int(last) + 1))
    return {int(value)}


def strip(text, pages):
    """Return `text` with fences removed from `pages`."""
    matches = list(PAGE.finditer(text))
    pieces = [text[:matches[0].start()]] if matches else [text]
    for index, match in enumerate(matches):
        number = int(match.group(1))
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[match.end():end]
        if number in pages:
            kept = []
            in_fence = False
            for line in body.splitlines():
                if line.startswith("```"):
                    in_fence = not in_fence
                    continue
                if not in_fence:
                    kept.append(line)
            body = "\n".join(kept)
        pieces.append(match.group(0) + body)
    cleaned = "".join(pieces)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.rstrip() + "\n"


def main(file, pages):
    """Strip `file` in place."""
    path = Path(file)
    path.write_text(strip(path.read_text(), parse_pages(pages)))
    print(path)


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.file, arguments.pages)
    sys.exit(0)
