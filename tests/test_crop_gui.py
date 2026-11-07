"""Pointer mapping and zoom anchoring, the parts that depend on GTK's event coordinates."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import crop_selection  # noqa: E402
import crop_gui  # noqa: E402


class Stub:
    """The only state `point_at` needs."""

    scale = 2.0


def test_pointer_pixels_are_canvas_coordinates():
    """Regression: a scrolled canvas must not have the scroll offset added twice.

    The drawing area's input window spans the page and moves with the scrolled content, so GTK
    reports pointer positions already in canvas coordinates. Adding the adjustments again put
    a new selection off by exactly the scroll amount.
    """
    x, y = crop_gui.CropWindow.point_at(Stub(), 300, 400)
    assert (x, y) == (150.0, 200.0)


def test_anchor_scroll_puts_a_page_point_under_the_cursor():
    """At 3x, page point (100, 200) under cursor (50, 40) needs scroll (250, 560)."""
    assert crop_selection.anchor_scroll((100, 200), 3.0, 50, 40) == (250, 560)


def test_anchor_scroll_round_trip():
    """After a zoom, the same page point stays under the same viewport pixel."""
    old_scale, new_scale = 3.0, 6.0
    hadj, vadj = 200.0, 300.0
    canvas_x, canvas_y = 300.0, 400.0
    page_x, page_y = canvas_x / old_scale, canvas_y / old_scale
    view_x, view_y = canvas_x - hadj, canvas_y - vadj
    left, top = crop_selection.anchor_scroll((page_x, page_y), new_scale, view_x, view_y)
    assert page_x * new_scale - left == pytest.approx(view_x)
    assert page_y * new_scale - top == pytest.approx(view_y)


def test_suffix_follows_the_filter_and_keeps_a_known_one(tmp_path):
    """A typed extension wins; otherwise the selected filter decides the format."""
    base = tmp_path / "p1_crop"
    assert crop_gui.CropWindow._with_suffix(base, "PNG image (*.png)") == tmp_path / "p1_crop.png"
    assert crop_gui.CropWindow._with_suffix(base, "SVG vector crop (*.svg)") == tmp_path / "p1_crop.svg"
    assert crop_gui.CropWindow._with_suffix(base.with_suffix(".svg"), "PNG image (*.png)") == base.with_suffix(".svg")


def test_path_is_optional(monkeypatch):
    """Without a path the tool opens the loader instead of failing inside argparse."""
    monkeypatch.setattr(sys, "argv", ["crop_gui.py"])
    assert crop_gui.parse_args().path is None


def test_loader_lists_part_pdfs_in_order(tmp_path):
    """The loader offers each part's PDF, sorted by folder, and ignores other files."""
    for name in ("B", "A"):
        folder = tmp_path / name
        folder.mkdir()
        (folder / f"{name}.pdf").write_bytes(b"%PDF-1.4\n")
    (tmp_path / "A" / "notes.txt").write_text("x")
    assert [pdf.parent.name for pdf in crop_gui.list_pdfs(tmp_path)] == ["A", "B"]
    assert crop_gui.list_pdfs(tmp_path / "missing") == []
