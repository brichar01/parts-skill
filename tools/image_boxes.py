"""List the placed image boxes on PDF pages.

`pdftohtml -xml` reports every image placement with its page, left, top, width and height in
points. `pdfimages -list` gives the intrinsic pixel dimensions, but not where an image sits on
the page; this module keeps the placement data that a crop or figure investigation needs.

The command-line interface prints one JSON object per line:

    python3 tools/image_boxes.py datasheet.pdf
    python3 tools/image_boxes.py datasheet.pdf --page 12-13
"""

import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, replace
from pathlib import Path

FIELDS = ("page", "index", "left", "top", "width", "height")


@dataclass(frozen=True)
class ImageBox:
    """One placed image on a page, in page points."""

    page: int
    index: int
    left: float
    top: float
    width: float
    height: float

    def as_dict(self):
        """Return the box as a JSON-ready dictionary."""
        return {field: getattr(self, field) for field in FIELDS}

    def as_row(self):
        """Return the box as a tuple for CSV output."""
        return tuple(getattr(self, field) for field in FIELDS)


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdf", type=Path, help="PDF to inspect")
    parser.add_argument("--page", action="append", metavar="N[-M]",
                        help="Page or page range to inspect; repeatable")
    return parser.parse_args()


def parse_pages(values):
    """Return the page numbers in specs such as `12`, `12-13` and `4,7`."""
    pages = set()
    for value in values or ():
        for part in value.split(","):
            if "-" in part:
                first, last = part.split("-", 1)
                pages.update(range(int(first), int(last) + 1))
            elif part:
                pages.add(int(part))
    return pages or None


def image_boxes(pdf, pages=None):
    """Return the image boxes in `pdf`, optionally limited to `pages`.

    `pages` is an iterable of page numbers or None for the whole document. Boxes are sorted
    top-to-bottom and left-to-right within each page, and `index` numbers them in that order.
    Coordinates come from `pdftohtml -zoom 1`, so they are in page points.
    """
    command = ["pdftohtml", "-xml", "-hidden", "-nodrm", "-zoom", "1", "-stdout"]
    selected = set(pages) if pages is not None else None
    if selected:
        command += ["-f", str(min(selected)), "-l", str(max(selected))]
    command.append(str(pdf))
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    root = ET.fromstring(result.stdout)

    boxes = []
    for page_element in root.findall("page"):
        page = int(page_element.get("number"))
        if selected is not None and page not in selected:
            continue
        for image_element in page_element.findall("image"):
            boxes.append(ImageBox(
                page,
                0,
                float(image_element.get("left")),
                float(image_element.get("top")),
                float(image_element.get("width")),
                float(image_element.get("height")),
            ))

    boxes.sort(key=lambda box: (box.page, box.top, box.left, box.width, box.height))
    numbered = []
    page, index = None, 0
    for box in boxes:
        if box.page != page:
            page, index = box.page, 0
        index += 1
        numbered.append(replace(box, index=index))
    return numbered


def main():
    """Print one JSON object per image box."""
    arguments = parse_args()
    for box in image_boxes(arguments.pdf, parse_pages(arguments.page)):
        print(json.dumps(box.as_dict(), separators=(",", ":")))


if __name__ == "__main__":
    sys.exit(main())
