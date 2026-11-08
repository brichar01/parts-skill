"""Crop a page-point box to SVG or PNG.

The box is `(left, top, right, bottom)` in PDF page points, the same coordinate frame
`pdf_vector_paths.py` prints. The output suffix chooses the format.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from crop_writer import write_crop  # noqa: E402


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdf", type=Path, help="Datasheet PDF")
    parser.add_argument("page", type=int, help="1-based page number")
    parser.add_argument("left", type=float, help="Left edge in page points")
    parser.add_argument("top", type=float, help="Top edge in page points")
    parser.add_argument("right", type=float, help="Right edge in page points")
    parser.add_argument("bottom", type=float, help="Bottom edge in page points")
    parser.add_argument("output", type=Path, help="SVG or PNG to write")
    parser.add_argument("--dpi", type=int, default=300, help="PNG resolution")
    return parser.parse_args()


def main(pdf, page, left, top, right, bottom, output, dpi):
    """Write the crop."""
    crop, size = write_crop(pdf, page, (left, top, right, bottom), output, dpi=dpi)
    suffix = "" if size is None else f", {size[0]}x{size[1]} px"
    print(f"{output}: {crop[0]:.1f},{crop[1]:.1f} {crop[2]:.1f}x{crop[3]:.1f} pt{suffix}")


if __name__ == "__main__":
    arguments = parse_args()
    main(
        arguments.pdf, arguments.page, arguments.left, arguments.top,
        arguments.right, arguments.bottom, arguments.output, arguments.dpi,
    )
