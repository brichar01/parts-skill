"""Render datasheet pages to cairo surfaces for the interactive crop tool.

The page is drawn from the SVG `pdftocairo` writes, not from a `pdftoppm` raster, so what the
window shows comes from the same drawing commands the saved crop will contain. The SVG is
parsed once per page by librsvg and re-rendered at each zoom, which takes about 0.13 s a page.

Rendering does not need a display: `cairo.ImageSurface` and librsvg work headless, so this
module is testable without starting GTK.
"""

import subprocess
import sys
from collections import OrderedDict
from pathlib import Path

import cairo
import gi

gi.require_version("Rsvg", "2.0")
from gi.repository import Rsvg  # noqa: E402  pylint: disable=wrong-import-position

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdf_vector_paths import page_box, page_svg  # noqa: E402

CACHE_PAGES = 4


def resolve_pdf(path):
    """Return the PDF for a part folder or a PDF path."""
    path = Path(path)
    if path.is_dir():
        named = path / f"{path.name}.pdf"
        if named.exists():
            return named
        found = sorted(path.glob("*.pdf"))
        if len(found) == 1:
            return found[0]
        raise SystemExit(f"no unambiguous PDF in {path}")
    if not path.is_file():
        raise SystemExit(f"no {path}")
    return path


def page_count(pdf):
    """Return the number of pages `pdfinfo` reports for `pdf`."""
    result = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=False)
    for line in result.stdout.splitlines():
        if line.startswith("Pages:"):
            try:
                return int(line.split()[1])
            except (IndexError, ValueError):
                break
    raise SystemExit(f"pdfinfo could not read {pdf}")


class PageRenderer:
    """Page SVGs rendered to cairo surfaces, with a small cache of parsed pages."""

    def __init__(self, pdf):
        """Open `pdf` and read its page count."""
        self.pdf = Path(pdf)
        self.pages = page_count(self.pdf)
        self._sizes = {}
        self._handles = OrderedDict()

    def page_size(self, page):
        """Return (width, height) of `page` in points."""
        if page not in self._sizes:
            self._sizes[page] = page_box(page_svg(self.pdf, page))[2:]
        return self._sizes[page]

    def handle(self, page):
        """Return the parsed librsvg handle for `page`, reusing a recent one."""
        if page in self._handles:
            self._handles.move_to_end(page)
        else:
            data = page_svg(self.pdf, page).encode()
            self._handles[page] = Rsvg.Handle.new_from_data(data)
            while len(self._handles) > CACHE_PAGES:
                self._handles.popitem(last=False)
        return self._handles[page]

    def render(self, page, scale, device_scale=1.0):
        """Return a white-backed surface of `page` at `scale` logical pixels per point.

        `device_scale` is the window scale factor: the surface gets that many device pixels per
        logical pixel, so text and hairlines stay sharp on a HiDPI screen.
        """
        width, height = self.page_size(page)
        surface = cairo.ImageSurface(
            cairo.FORMAT_ARGB32,
            max(1, round(width * scale * device_scale)),
            max(1, round(height * scale * device_scale)),
        )
        surface.set_device_scale(device_scale, device_scale)
        context = cairo.Context(surface)
        context.set_source_rgb(1.0, 1.0, 1.0)
        context.paint()
        context.scale(scale, scale)
        viewport = Rsvg.Rectangle()
        viewport.x, viewport.y = 0.0, 0.0
        viewport.width, viewport.height = width, height
        self.handle(page).render_document(context, viewport)
        return surface
