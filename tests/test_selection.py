"""Selection rules: ordering, moving, resizing, hit-testing and snapping."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import crop_selection  # noqa: E402
from pdf_vector_paths import crop_page_svg  # noqa: E402

PAGE = (612.0, 792.0)
BOX = (100.0, 200.0, 300.0, 350.0)


def test_normalize_orders_and_clips():
    """A box dragged up and left comes back ordered and inside the page."""
    assert crop_selection.normalize((300, 350, 100, 200), *PAGE) == BOX
    assert crop_selection.normalize((-10, -10, 700, 900), *PAGE) == (0, 0, 612, 792)


def test_snap_uses_whole_origin_and_size():
    """Snapping rounds the origin and the size, as `crop_page_svg` does."""
    assert crop_selection.snap((100.4, 200.6, 300.5, 350.4)) == (100, 201, 300, 351)
    assert crop_selection.snap((100.4, 200.6, 100.4, 200.6)) == (100, 201, 101, 202)


def test_snap_matches_the_written_crop(line_pdf):
    """The snapped selection is exactly the crop the tool will write."""
    box = (100.4, 200.6, 300.5, 350.4)
    left, top, width, height = crop_page_svg(line_pdf, 1, box, PAGE)[1]
    assert crop_selection.snap(box) == (left, top, left + width, top + height)


def test_move_stops_at_the_page_edges():
    """Moving a selection cannot push it off the page."""
    assert crop_selection.move(BOX, 10, -5, *PAGE) == (110, 195, 310, 345)
    assert crop_selection.move(BOX, 1000, 1000, *PAGE) == (412, 642, 612, 792)
    assert crop_selection.move(BOX, -1000, -1000, *PAGE) == (0, 0, 200, 150)


def test_resize_moves_one_edge():
    """Each handle moves only the edges it names."""
    assert crop_selection.resize(BOX, "e", 400, 0, *PAGE)[2] == 400
    assert crop_selection.resize(BOX, "nw", 50, 100, *PAGE) == (50, 100, 300, 350)
    assert crop_selection.resize(BOX, "s", 0, 500, *PAGE) == (100, 200, 300, 500)


def test_resize_crossing_normalizes():
    """Dragging the left edge past the right one flips rather than inverts the box."""
    assert crop_selection.resize(BOX, "w", 400, 0, *PAGE) == (300, 200, 400, 350)


def test_hit_reports_handles_body_and_outside():
    """Hit-testing finds a corner, an edge, the body and nothing beyond it."""
    assert crop_selection.hit(BOX, 100, 200, 3) == "nw"
    assert crop_selection.hit(BOX, 200, 200, 3) == "n"
    assert crop_selection.hit(BOX, 200, 275, 3) == "inside"
    assert crop_selection.hit(BOX, 500, 500, 3) is None
    assert crop_selection.hit(None, 200, 200, 3) is None


def test_handle_points_are_the_eight_midpoints():
    """The handle map covers corners and edge midpoints."""
    points = crop_selection.handle_points(BOX)
    assert tuple(points) == crop_selection.HANDLES
    assert points["n"] == (200.0, 200.0)
    assert points["e"] == (300.0, 275.0)
    assert points["sw"] == (100.0, 350.0)


def test_usable_and_size_mm():
    """A degenerate drag is not usable; millimetre sizes scale by 25.4/72."""
    assert not crop_selection.usable(None)
    assert not crop_selection.usable((10, 10, 10.5, 50))
    assert crop_selection.usable(BOX)
    width_mm, height_mm = crop_selection.size_mm(BOX)
    assert round(width_mm, 2) == 70.56
    assert round(height_mm, 2) == 52.92
