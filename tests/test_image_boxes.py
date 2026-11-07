"""Reading image placements from pdftohtml and writing them as CSV."""

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import image_boxes  # noqa: E402
import image_boxes_csv  # noqa: E402

XML = """<?xml version="1.0" encoding="UTF-8"?>
<pdf2xml>
  <page number="2" width="612" height="792">
    <image top="300" left="100" width="50" height="60" src="bottom.png"/>
    <image top="100" left="20" width="10" height="20" src="top.png"/>
  </page>
  <page number="3" width="612" height="792">
    <image top="50" left="40" width="30" height="35" src="other.png"/>
  </page>
</pdf2xml>
"""


def fake_run(command, **kwargs):
    """Stand in for pdftohtml, returning the two-page XML above."""
    assert command[-1] == "datasheet.pdf"
    assert "-zoom" in command and command[command.index("-zoom") + 1] == "1"
    return SimpleNamespace(stdout=XML)


def test_parse_pages_accepts_ranges_and_lists():
    """Page specs can be single pages, ranges, or comma-separated lists."""
    assert image_boxes.parse_pages(["12", "14-16", "20,22"]) == {12, 14, 15, 16, 20, 22}
    assert image_boxes.parse_pages([]) is None


def test_image_boxes_sorts_and_numbers_one_page(monkeypatch):
    """Only requested pages are kept, sorted top-to-bottom with per-page indices."""
    monkeypatch.setattr(image_boxes.subprocess, "run", fake_run)
    boxes = image_boxes.image_boxes(Path("datasheet.pdf"), {2})
    assert [box.as_dict() for box in boxes] == [
        {"page": 2, "index": 1, "left": 20.0, "top": 100.0, "width": 10.0, "height": 20.0},
        {"page": 2, "index": 2, "left": 100.0, "top": 300.0, "width": 50.0, "height": 60.0},
    ]


def test_page_range_limits_pdftohtml(monkeypatch):
    """A page selection is passed to pdftohtml as a contiguous range."""
    commands = []

    def capture(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(stdout=XML)

    monkeypatch.setattr(image_boxes.subprocess, "run", capture)
    image_boxes.image_boxes(Path("datasheet.pdf"), {2, 3})
    start = commands[0].index("-f")
    assert commands[0][start:start + 4] == ["-f", "2", "-l", "3"]


def test_csv_wrapper_writes_a_header_and_rows(monkeypatch, capsys):
    """The wrapper prints CSV with no extra text."""
    arguments = SimpleNamespace(pdf=Path("datasheet.pdf"), page=["2"])
    monkeypatch.setattr(image_boxes_csv, "parse_args", lambda: arguments)
    monkeypatch.setattr(image_boxes_csv, "image_boxes", lambda pdf, pages: [
        image_boxes.ImageBox(2, 1, 20.0, 100.0, 10.0, 20.0),
        image_boxes.ImageBox(2, 2, 100.0, 300.0, 50.0, 60.0),
    ])
    image_boxes_csv.main()
    assert capsys.readouterr().out == (
        "page,index,left,top,width,height\n"
        "2,1,20.0,100.0,10.0,20.0\n"
        "2,2,100.0,300.0,50.0,60.0\n"
    )
