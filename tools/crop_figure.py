"""Crop a region of a datasheet page to PNG at high resolution.

The box is given in pixels of the 100 dpi page render, so it can be read straight off that image.
"""

import argparse
import subprocess
from pathlib import Path

RENDER_DPI = 100
CROP_DPI = 200


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdf", type=Path, help="Datasheet PDF")
    parser.add_argument("page", type=int, help="1-based page number")
    parser.add_argument("left", type=int, help="Left edge in render pixels")
    parser.add_argument("top", type=int, help="Top edge in render pixels")
    parser.add_argument("right", type=int, help="Right edge in render pixels")
    parser.add_argument("bottom", type=int, help="Bottom edge in render pixels")
    parser.add_argument("output_png", type=Path, help="PNG to write")
    return parser.parse_args()


def main(pdf, page, left, top, right, bottom, output_png):
    """Write the cropped region of `page` to `output_png`."""
    scale = CROP_DPI / RENDER_DPI
    stem = output_png.with_suffix("")
    subprocess.run(
        [
            "pdftoppm", "-png", "-singlefile", "-r", str(CROP_DPI),
            "-f", str(page), "-l", str(page),
            "-x", str(round(left * scale)), "-y", str(round(top * scale)),
            "-W", str(round((right - left) * scale)), "-H", str(round((bottom - top) * scale)),
            str(pdf), str(stem),
        ],
        check=True,
    )
    print(output_png)


if __name__ == "__main__":
    arguments = parse_args()
    main(
        arguments.pdf, arguments.page, arguments.left, arguments.top,
        arguments.right, arguments.bottom, arguments.output_png,
    )
