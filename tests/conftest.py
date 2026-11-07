"""Shared fixtures: the tools live outside the package, so put them on the path."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

PAGE_WIDTH = 612
PAGE_HEIGHT = 792


def _pdf_bytes(width, height):
    """Return a one-page PDF with a single diagonal line, as bytes."""
    stream = b"1 0 0 RG 3 w 50 50 m 550 750 l S\n"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] "
        f"/Contents 4 0 R /Resources << >> >>".encode(),
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"endstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n" % (len(objects) + 1)
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1, xref,
    )
    return bytes(out)


@pytest.fixture
def line_pdf(tmp_path):
    """A one-page 612x792 pt PDF with a red line from (50, 50) to (550, 750)."""
    path = tmp_path / "line.pdf"
    path.write_bytes(_pdf_bytes(PAGE_WIDTH, PAGE_HEIGHT))
    return path
