"""The cairo renderer: page sizes, zoom, device scale, and rendering a crop."""

import sys
from pathlib import Path

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from pdf_page_view import PageRenderer  # noqa: E402
from pdf_vector_paths import crop_page_svg  # noqa: E402


def non_white_pixels(surface):
    """Return how many pixels of `surface` are not opaque white."""
    data = surface.get_data()
    stride = surface.get_stride()
    count = 0
    for y in range(surface.get_height()):
        row = data[y * stride:y * stride + surface.get_width() * 4]
        for x in range(0, len(row), 4):
            blue, green, red, alpha = row[x:x + 4]
            if (red, green, blue, alpha) != (255, 255, 255, 255):
                count += 1
    return count


def test_page_count_and_size(line_pdf):
    """The renderer reads the page count and the page size in points."""
    renderer = PageRenderer(line_pdf)
    assert renderer.pages == 1
    assert renderer.page_size(1) == (612.0, 792.0)


def test_render_size_follows_zoom_and_device_scale(line_pdf):
    """Device pixels are points times zoom times the window scale factor."""
    renderer = PageRenderer(line_pdf)
    plain = renderer.render(1, 1.0, 1.0)
    assert (plain.get_width(), plain.get_height()) == (612, 792)
    hidpi = renderer.render(1, 2.0, 2.0)
    assert (hidpi.get_width(), hidpi.get_height()) == (2448, 3168)
    assert hidpi.get_device_scale() == (2.0, 2.0)


def test_render_paints_the_page(line_pdf):
    """The line in the synthetic page reaches the surface over a white background."""
    surface = PageRenderer(line_pdf).render(1, 1.0, 1.0)
    assert non_white_pixels(surface) > 100


def test_cropped_svg_renders_through_cairo(line_pdf):
    """A crop from crop_page_svg is a valid SVG that draws ink at its own size."""
    import gi

    gi.require_version("Rsvg", "2.0")
    from gi.repository import Rsvg

    svg, crop = crop_page_svg(line_pdf, 1, (250, 342, 350, 442))
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, crop[2], crop[3])
    context = cairo.Context(surface)
    context.set_source_rgb(1, 1, 1)
    context.paint()
    handle = Rsvg.Handle.new_from_data(svg.encode())
    viewport = Rsvg.Rectangle()
    viewport.width, viewport.height = crop[2], crop[3]
    handle.render_document(context, viewport)
    assert non_white_pixels(surface) > 100
