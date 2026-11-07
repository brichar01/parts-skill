"""Read the vector paths of one datasheet page.

A PDF keeps line art as drawing operators, not as pixels. `pdftocairo -svg` turns a page into
SVG, which is XML text, and this module parses that text back into paths with page coordinates.
It expands a `<use>` of a reused figure group, the way Poppler stores a graph drawn once and
placed several times, and skips glyph outlines. Use it to inspect graphs, schematics, table
rules and package drawings, or as the low-level reader for `vector_graphs.py`.

The SVG text is glyph outlines, not characters. Pair it with `pdftotext -bbox` (also exposed
here) when the labels matter.

This module also owns the crop geometry. `pdftocairo` keeps the full page size when given a
crop and centres the drawn content on it, so a cropped SVG needs its root viewBox rewritten.
Both `vector_graphs.py` and the interactive crop tool go through `crop_page_svg`, so their
output is identical by construction.
"""

import argparse
import html
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

SVG_NS = "{http://www.w3.org/2000/svg}"
XLINK_NS = "{http://www.w3.org/1999/xlink}"
XHTML_NS = "{http://www.w3.org/1999/xhtml}"
NUMBER = r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?"
PATH_COMMAND = re.compile(r"([MmZzLlHhVvCcSsQqTtAa])([^MmZzLlHhVvCcSsQqTtAa]*)")
TRANSFORM = re.compile(r"matrix\(([^)]*)\)")
RGB = re.compile(r"rgb\(([\d.]+)%,\s*([\d.]+)%,\s*([\d.]+)%\)")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
BARE_AMP = re.compile(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)")
WORD_TAG = re.compile(r"<word\b([^>]*)>(.*?)</word>", re.DOTALL)
ATTRIBUTE = re.compile(r'(xMin|xMax|yMin|yMax)="([^"]*)"')
SVG_TAG = re.compile(r"<svg\b[^>]*>")
VIEWBOX = re.compile(r'\bviewBox="([^"]*)"')
WIDTH = re.compile(r'\bwidth="[^"]*"')
HEIGHT = re.compile(r'\bheight="[^"]*"')


@dataclass
class Drawing:
    """One SVG path with page coordinates, style and bounds."""

    stroke: str | None
    fill: str | None
    width: float
    points: list[tuple[float, float]]
    bbox: tuple[float, float, float, float]
    closed: bool
    path: str

    @property
    def n(self):
        """Return the number of on-path vertices."""
        return len(self.points)

    @property
    def stroked(self):
        """Return True when the path has a visible stroke."""
        return bool(self.stroke and self.stroke != "none")


@dataclass
class Word:
    """One word from `pdftotext -bbox`, as a box in page points."""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def cx(self):
        """Return the horizontal centre."""
        return (self.x0 + self.x1) / 2

    @property
    def cy(self):
        """Return the vertical centre."""
        return (self.y0 + self.y1) / 2


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdf", type=Path, help="Datasheet PDF")
    parser.add_argument("page", type=int, help="1-based page number")
    parser.add_argument("--stroked", action="store_true", help="List stroked paths only")
    parser.add_argument("--min-points", type=int, default=0, metavar="N", help="Skip paths with fewer than N points")
    parser.add_argument("--svg-out", type=Path, help="Write the page SVG here")
    return parser.parse_args()


def page_svg(pdf, page, crop=None):
    """Return the SVG text for one page of `pdf`.

    With `crop` as (left, top, width, height) in points, Poppler emits only the drawing
    commands that intersect that box and centres the result on the page. This keeps a figure
    crop small. Use `crop_page_svg` for a standalone crop whose viewBox is already correct.
    """
    command = ["pdftocairo", "-svg", "-f", str(page), "-l", str(page)]
    if crop:
        left, top, width, height = (round(value) for value in crop)
        command += ["-r", "72", "-x", str(left), "-y", str(top), "-W", str(width), "-H", str(height)]
    command += [str(pdf), "-"]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def page_box(svg):
    """Return the page viewBox of `svg` as (x, y, width, height)."""
    match = VIEWBOX.search(SVG_TAG.search(svg).group(0))
    if not match:
        return 0.0, 0.0, 612.0, 792.0
    return tuple(float(value) for value in match.group(1).split())


def crop_svg(svg, box):
    """Return `svg` with its root viewBox and size set to `box`."""
    x, y, width, height = box
    match = SVG_TAG.search(svg)
    tag = match.group(0)
    new = WIDTH.sub(f'width="{width:.3f}pt"', tag)
    new = HEIGHT.sub(f'height="{height:.3f}pt"', new)
    new = VIEWBOX.sub(f'viewBox="{x:.3f} {y:.3f} {width:.3f} {height:.3f}"', new, count=1)
    return svg[:match.start()] + new + svg[match.end():]


def centered_crop_svg(svg, page_width, page_height, crop):
    """Return a cropped SVG whose viewBox is the centred crop `pdftocairo` produced."""
    width, height = crop[2], crop[3]
    return crop_svg(svg, ((page_width - width) / 2, (page_height - height) / 2, width, height))


def clamp_box(box, page_width, page_height):
    """Return `box` as (left, top, right, bottom), ordered and clipped to the page."""
    x0, y0, x1, y1 = box
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    return (
        min(max(x0, 0.0), page_width), min(max(y0, 0.0), page_height),
        min(max(x1, 0.0), page_width), min(max(y1, 0.0), page_height),
    )


def crop_page_svg(pdf, page, box, page_pt=None):
    """Return (cropped SVG text, crop box) for a region of one page.

    `box` is (left, top, right, bottom) in page points. The box is clipped to the page and
    rounded to whole points, because `pdftocairo` takes integer offsets, and the same rounded
    box is returned so a caller can draw exactly what it writes. `page_pt` is (width, height)
    in points; pass it when the caller already parsed the page SVG to save a `pdftocairo` run.
    """
    if page_pt is None:
        page_pt = page_box(page_svg(pdf, page))[2:]
    left, top, right, bottom = clamp_box(box, *page_pt)
    # Round the origin and the size, the way `vector_graphs` always has, so existing crops keep
    # their exact boxes. The returned crop is what a caller must draw to stay truthful.
    crop = (int(round(left)), int(round(top)),
            max(1, int(round(right - left))), max(1, int(round(bottom - top))))
    return centered_crop_svg(page_svg(pdf, page, crop), page_pt[0], page_pt[1], crop), crop


def page_words(pdf, page):
    """Return the `pdftotext -bbox` words for one page of `pdf`."""
    xml = subprocess.run(
        ["pdftotext", "-f", str(page), "-l", str(page), "-bbox", str(pdf), "-"],
        check=True, capture_output=True, text=True,
    ).stdout
    # A symbol font can leave a control character in the text, which is not valid XML.
    xml = BARE_AMP.sub("&amp;", CONTROL.sub(" ", xml))
    words = []
    try:
        root = ET.fromstring(xml)
        for word in root.iter(XHTML_NS + "word"):
            words.append(Word(
                (word.text or "").strip(),
                float(word.get("xMin")), float(word.get("yMin")),
                float(word.get("xMax")), float(word.get("yMax")),
            ))
        return words
    except ET.ParseError:
        # Last resort: read the simple word tags directly if the page still is not XML.
        for match in WORD_TAG.finditer(xml):
            attributes = dict(ATTRIBUTE.findall(match.group(1)))
            if len(attributes) != 4:
                continue
            words.append(Word(
                html.unescape(match.group(2)).strip(),
                float(attributes["xMin"]), float(attributes["yMin"]),
                float(attributes["xMax"]), float(attributes["yMax"]),
            ))
        return words


def parse_transform(text):
    """Return the affine matrix in `text`, or the identity."""
    match = TRANSFORM.search(text or "")
    if not match:
        return [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
    values = [float(v) for v in re.split(r"[ ,]+", match.group(1).strip())]
    return values


def combine(outer, inner):
    """Return the matrix that applies `inner` then `outer`."""
    a, b, c, d, e, f = outer
    A, B, C, D, E, F = inner
    return [
        a * A + c * B, b * A + d * B,
        a * C + c * D, b * C + d * D,
        a * E + c * F + e, b * E + d * F + f,
    ]


def apply(matrix, point):
    """Return `point` transformed by `matrix`."""
    a, b, c, d, e, f = matrix
    x, y = point
    return a * x + c * y + e, b * x + d * y + f


def path_points(path):
    """Return (on-path points, all control points) for an SVG path string.

    Handles every command Poppler emits. Control points are used for bounds only, so a curve
    never looks smaller than it is. A relative command is resolved against the current point.
    """
    points, bounds = [], []
    current = start = (0.0, 0.0)
    for match in PATH_COMMAND.finditer(path):
        command = match.group(1)
        values = [float(v) for v in re.findall(NUMBER, match.group(2))]
        upper = command.upper()
        relative = command.islower()
        if upper == "Z":
            current = start
            continue
        size = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7}[upper]
        for offset in range(0, len(values) - size + 1, size):
            chunk = values[offset:offset + size]
            if upper in ("M", "L"):
                x, y = chunk
                point = (current[0] + x, current[1] + y) if relative else (x, y)
                points.append(point)
                bounds.append(point)
                if upper == "M" and offset == 0:
                    start = point
                current = point
            elif upper == "H":
                x = current[0] + chunk[0] if relative else chunk[0]
                point = (x, current[1])
                points.append(point)
                bounds.append(point)
                current = point
            elif upper == "V":
                y = current[1] + chunk[0] if relative else chunk[0]
                point = (current[0], y)
                points.append(point)
                bounds.append(point)
                current = point
            elif upper == "C":
                raw = [(chunk[i], chunk[i + 1]) for i in range(0, 6, 2)]
                if relative:
                    raw = [(current[0] + x, current[1] + y) for x, y in raw]
                bounds.extend(raw)
                points.append(raw[-1])
                current = raw[-1]
            elif upper == "S":
                raw = [(chunk[i], chunk[i + 1]) for i in range(0, 4, 2)]
                if relative:
                    raw = [(current[0] + x, current[1] + y) for x, y in raw]
                bounds.extend(raw)
                points.append(raw[-1])
                current = raw[-1]
            elif upper == "Q":
                raw = [(chunk[i], chunk[i + 1]) for i in range(0, 4, 2)]
                if relative:
                    raw = [(current[0] + x, current[1] + y) for x, y in raw]
                bounds.extend(raw)
                points.append(raw[-1])
                current = raw[-1]
            elif upper == "T":
                raw = (chunk[0], chunk[1])
                point = (current[0] + raw[0], current[1] + raw[1]) if relative else raw
                bounds.append(point)
                points.append(point)
                current = point
            elif upper == "A":
                raw = (chunk[5], chunk[6])
                point = (current[0] + raw[0], current[1] + raw[1]) if relative else raw
                points.append(point)
                bounds.append(point)
                current = point
    return points, bounds


def _walk(element, matrix, out, ids, seen=frozenset()):
    """Collect (path element, matrix) pairs under `element`.

    A `<defs>` block is skipped, because its contents are only drawn where a `<use>` puts them.
    A `<use>` that points at a figure group is expanded with the use transform, which is how
    Poppler reuses a graph across a page. Glyph uses are left alone, since their paths are text.
    """
    if element.tag == SVG_NS + "defs":
        return
    if element.tag == SVG_NS + "use":
        href = element.get(XLINK_NS + "href") or element.get("href") or ""
        if href.startswith("#") and not href.startswith("#glyph-"):
            target = ids.get(href[1:])
            if target is not None and href[1:] not in seen:
                use_matrix = combine(matrix, parse_transform(element.get("transform")))
                x = float(element.get("x") or 0)
                y = float(element.get("y") or 0)
                use_matrix = combine(use_matrix, [1.0, 0.0, 0.0, 1.0, x, y])
                _walk(target, use_matrix, out, ids, seen | {href[1:]})
        return
    matrix = combine(matrix, parse_transform(element.get("transform")))
    if element.tag == SVG_NS + "path":
        out.append((element, matrix))
    for child in element:
        _walk(child, matrix, out, ids, seen)


def get_drawings(svg):
    """Return every drawn path in `svg` as a Drawing in page points."""
    root = ET.fromstring(svg)
    ids = {element.get("id"): element for element in root.iter() if element.get("id")}
    pairs = []
    _walk(root, [1.0, 0.0, 0.0, 1.0, 0.0, 0.0], pairs, ids)
    drawings = []
    for element, matrix in pairs:
        path = element.get("d", "")
        if not path:
            continue
        points, bounds = path_points(path)
        if not bounds:
            continue
        page_bounds = [apply(matrix, point) for point in bounds]
        xs = [point[0] for point in page_bounds]
        ys = [point[1] for point in page_bounds]
        drawings.append(Drawing(
            stroke=element.get("stroke"),
            fill=element.get("fill"),
            width=float(element.get("stroke-width") or 0),
            points=[apply(matrix, point) for point in points],
            bbox=(min(xs), min(ys), max(xs), max(ys)),
            closed=bool(re.search(r"[Zz]", path)),
            path=path,
        ))
    return drawings


def color_name(color):
    """Return a short name for an SVG RGB colour."""
    match = RGB.search(color or "")
    if not match:
        return color or "none"
    red, green, blue = (float(value) for value in match.groups())
    if red > 80 and green < 25 and blue < 25:
        return "red"
    if green > 25 and blue > 30 and red < 30:
        return "teal"
    if red > 90 and green > 90 and blue > 90:
        return "white"
    if abs(red - green) < 3 and abs(green - blue) < 3:
        return "black" if red < 25 else "gray"
    if blue > 80 and red < 25 and green < 25:
        return "blue"
    if green > 80 and red < 25 and blue < 25:
        return "green"
    return f"rgb({red:.0f},{green:.0f},{blue:.0f})"


def main(pdf, page, stroked, min_points, svg_out):
    """Print the paths of one page, and optionally write the page SVG."""
    svg = page_svg(pdf, page)
    if svg_out:
        svg_out.write_text(svg)
    drawings = get_drawings(svg)
    print(f"page {page}: {len(drawings)} paths")
    print("points\tstroke\tfill\twidth\tbbox\tclosed")
    for d in drawings:
        if stroked and not d.stroked:
            continue
        if d.n < min_points:
            continue
        x0, y0, x1, y1 = d.bbox
        print(f"{d.n}\t{color_name(d.stroke)}\t{color_name(d.fill)}\t{d.width:.2f}\t"
              f"({x0:.1f},{y0:.1f})-({x1:.1f},{y1:.1f})\t{'yes' if d.closed else ''}")


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.pdf, arguments.page, arguments.stroked, arguments.min_points, arguments.svg_out)
