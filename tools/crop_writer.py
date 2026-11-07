"""Write a selected region of a datasheet page as SVG or PNG.

The SVG comes from `pdf_vector_paths.crop_page_svg`, the same geometry `vector_graphs.py`
uses, so an interactive crop and an automatic one are the same file. The PNG is that SVG
rasterised through librsvg and cairo at the requested resolution, so both formats always
show the same pixels.
"""

import sys
from pathlib import Path

import cairo
import gi

gi.require_version("Rsvg", "2.0")
from gi.repository import Rsvg  # noqa: E402  pylint: disable=wrong-import-position

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdf_vector_paths import crop_page_svg  # noqa: E402

MAX_PIXELS = 80_000_000


def write_crop(pdf, page, box, path, dpi=300, page_pt=None):
    """Write `box` (page points) of `page` to `path`.

    The format follows the file suffix: `.svg` writes the vector crop, `.png` rasterises it at
    `dpi`. Returns (crop box, pixel size or None for SVG).
    """
    path = Path(path)
    svg, crop = crop_page_svg(pdf, page, box, page_pt)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".png":
        return crop, write_png(svg, crop, path, dpi)
    path.write_text(svg)
    return crop, None


def write_png(svg, crop, path, dpi=300):
    """Rasterise a cropped SVG to `path` at `dpi`; return the pixel size."""
    width_pt, height_pt = crop[2], crop[3]
    width = max(1, round(width_pt * dpi / 72))
    height = max(1, round(height_pt * dpi / 72))
    if width * height > MAX_PIXELS:
        raise ValueError(
            f"{width}×{height} px is over the {MAX_PIXELS // 1_000_000} megapixel limit; "
            "choose a smaller region or a lower dpi"
        )
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    context = cairo.Context(surface)
    context.set_source_rgb(1.0, 1.0, 1.0)
    context.paint()
    context.scale(width / width_pt, height / height_pt)
    handle = Rsvg.Handle.new_from_data(svg.encode())
    viewport = Rsvg.Rectangle()
    viewport.width, viewport.height = width_pt, height_pt
    handle.render_document(context, viewport)
    surface.write_to_png(str(path))
    return width, height


def suggested_name(page):
    """Return the default crop file stem for a page."""
    return f"p{page}_crop"
