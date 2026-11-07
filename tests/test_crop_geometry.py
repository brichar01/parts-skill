"""Crop geometry: page boxes, clipping, and the centred viewBox `pdftocairo` needs."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from pdf_vector_paths import (  # noqa: E402
    clamp_box, crop_page_svg, crop_svg, page_box, page_svg,
)


def test_page_box_of_full_page(line_pdf):
    """The full page SVG reports the MediaBox in points."""
    assert page_box(page_svg(line_pdf, 1)) == (0.0, 0.0, 612.0, 792.0)


def test_crop_page_svg_centres_the_crop(line_pdf):
    """A crop keeps Poppler's centred origin and gets a viewBox that matches."""
    svg, crop = crop_page_svg(line_pdf, 1, (100, 200, 300, 350))
    assert crop == (100, 200, 200, 150)
    assert 'viewBox="206.000 321.000 200.000 150.000"' in svg
    assert 'width="200.000pt"' in svg
    assert 'height="150.000pt"' in svg


def test_crop_page_svg_uses_known_page_pt(line_pdf):
    """Passing page_pt skips the extra full-page parse and gives the same crop."""
    plain_svg, plain_crop = crop_page_svg(line_pdf, 1, (10, 20, 110, 120))
    fast_svg, fast_crop = crop_page_svg(line_pdf, 1, (10, 20, 110, 120), (612.0, 792.0))
    assert fast_crop == plain_crop
    assert fast_svg == plain_svg


def test_crop_page_svg_clips_to_the_page(line_pdf):
    """A box that runs off the page is clipped before the integer crop is taken."""
    _, crop = crop_page_svg(line_pdf, 1, (-50, -50, 900, 900))
    assert crop == (0, 0, 612, 792)


def test_crop_page_svg_keeps_a_minimum_size(line_pdf):
    """A degenerate selection still produces a one-point crop Poppler will accept."""
    _, crop = crop_page_svg(line_pdf, 1, (10, 10, 10.2, 10.2))
    assert crop[2] >= 1 and crop[3] >= 1


def test_clamp_box_orders_and_clips():
    """Clamping puts the corners in order and keeps them inside the page."""
    assert clamp_box((300, 400, 100, 200), 612, 792) == (100, 200, 300, 400)
    assert clamp_box((-10, -10, 700, 900), 612, 792) == (0, 0, 612, 792)


def test_crop_svg_rewrites_only_the_root():
    """crop_svg changes the root width, height and viewBox and nothing else."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="612pt" height="792pt" '
        'viewBox="0 0 612 792"><g id="keep"/></svg>'
    )
    result = crop_svg(svg, (1, 2, 3, 4))
    assert 'width="3.000pt"' in result
    assert 'height="4.000pt"' in result
    assert 'viewBox="1.000 2.000 3.000 4.000"' in result
    assert '<g id="keep"/>' in result
