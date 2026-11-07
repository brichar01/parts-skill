"""Print the image boxes of a PDF as CSV on stdout.

This is the thin CSV wrapper around `image_boxes.image_boxes`; see that module for the
coordinates and page-selection details.
"""

import csv
import sys

from image_boxes import FIELDS, image_boxes, parse_args, parse_pages


def main():
    """Write a CSV header and one row per image placement."""
    arguments = parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(FIELDS)
    for box in image_boxes(arguments.pdf, parse_pages(arguments.page)):
        writer.writerow(box.as_row())


if __name__ == "__main__":
    sys.exit(main())
