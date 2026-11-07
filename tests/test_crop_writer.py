"""Writing crops: SVG geometry, PNG resolution, ink and the guard rails."""

import sys
from pathlib import Path

import cairo
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import crop_writer  # noqa: E402

BOX = (250, 342, 350, 442)  # 100x100 pt of the synthetic page, crossed by its line
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def pixel(surface, x, y):
    """Return (red, green, blue, alpha) from a cairo surface."""
    data = surface.get_data()
    offset = y * surface.get_stride() + x * 4
    blue, green, red, alpha = data[offset:offset + 4]
    return red, green, blue, alpha


def test_writes_a_centred_vector_crop(line_pdf, tmp_path):
    """The SVG has the crop's size and Poppler's centred viewBox, and no pixel size."""
    path = tmp_path / "crops" / "p1_crop.svg"
    crop, pixels = crop_writer.write_crop(line_pdf, 1, BOX, path)
    assert crop == (250, 342, 100, 100)
    assert pixels is None
    text = path.read_text()
    assert 'width="100.000pt"' in text
    assert 'height="100.000pt"' in text
    assert 'viewBox="256.000 346.000 100.000 100.000"' in text


def test_png_size_follows_dpi(line_pdf, tmp_path):
    """PNG pixels are points times dpi over 72."""
    path = tmp_path / "p1_72.png"
    _, pixels = crop_writer.write_crop(line_pdf, 1, BOX, path, dpi=72)
    assert pixels == (100, 100)
    assert path.read_bytes()[:8] == PNG_MAGIC

    path = tmp_path / "p1_144.png"
    _, pixels = crop_writer.write_crop(line_pdf, 1, BOX, path, dpi=144)
    assert pixels == (200, 200)


def test_png_has_white_paper_and_ink(line_pdf, tmp_path):
    """The PNG is opaque, white at a corner, and red where the line crosses the centre."""
    path = tmp_path / "p1.png"
    crop_writer.write_crop(line_pdf, 1, BOX, path, dpi=72)
    surface = cairo.ImageSurface.create_from_png(str(path))
    assert pixel(surface, 2, 2) == (255, 255, 255, 255)
    red, green, blue, alpha = pixel(surface, 50, 50)
    assert red > 150 and green < 100 and alpha == 255


def test_png_rejects_an_absurd_size(line_pdf, tmp_path):
    """A region that would need more than 80 megapixels is refused before allocating."""
    path = tmp_path / "huge.png"
    with pytest.raises(ValueError, match="megapixel"):
        crop_writer.write_crop(line_pdf, 1, (0, 0, 612, 792), path, dpi=1200)
    assert not path.exists()


def test_suggested_name():
    """The dialog's default stem names the page."""
    assert crop_writer.suggested_name(12) == "p12_crop"
