"""Extract vector graphs from a datasheet: SVG crops and calibrated curve data.

Graphs in a vector PDF are stroked polylines. This script finds the plot frames on a page,
calibrates each frame from the tick labels `pdftotext -bbox` reports, and writes:

- `<figure>.svg`   a vector crop of the plot, labels and caption
- `<figure>_curves.csv`  one row per plotted point, in axis units

It reads `figures/figures.tsv`, when present, to name the crops after the files already in the
part folder. Run without --write to see what it would do.
"""

import argparse
import csv
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdf_vector_paths import (  # noqa: E402
    Drawing, color_name, crop_page_svg, get_drawings, page_box, page_svg, page_words,
)

VALUE = re.compile(r"^([-−–]?\s*(?:\d+(?:\.\d+)?|\.\d+))\s*([kKmMµuUnNpP]?)$")
SUFFIX = {"": 1.0, "k": 1e3, "K": 1e3, "M": 1e6, "m": 1e-3, "µ": 1e-6, "u": 1e-6, "U": 1e-6, "n": 1e-9, "N": 1e-9, "p": 1e-12, "P": 1e-12}
FIGURE_MARKER = ("图", "Figure", "FIGURE", "Fig.")
FRAME_MIN_AREA = 8000
FRAME_MIN_WIDTH = 0.3
FRAME_LINE_MIN_WIDTH = 0.15
CURVE_MIN_WIDTH = 0.3
CURVE_MIN_SPAN = 40.0


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("part", type=Path, help="Part folder, such as THVD1450D")
    parser.add_argument("--page", action="append", metavar="N[-M]", help="Page or page range; repeatable")
    parser.add_argument("--write", action="store_true", help="Write SVG and CSV files")
    parser.add_argument("--out-dir", type=Path, help="Output directory, default <part>/figures")
    parser.add_argument("--margin-left", type=float, default=30.0, help="Points of left margin")
    parser.add_argument("--margin-top", type=float, default=8.0, help="Points of top margin")
    parser.add_argument("--margin-right", type=float, default=20.0, help="Points of right margin")
    parser.add_argument("--margin-bottom", type=float, default=70.0, help="Points of bottom margin")
    parser.add_argument("--verbose", action="store_true", help="Report pages with no plot frame")
    return parser.parse_args()


def parse_pages(values):
    """Return the sorted page numbers in specs such as `12` and `12-17`."""
    pages = set()
    for value in values:
        if "-" in value:
            first, last = value.split("-", 1)
            pages.update(range(int(first), int(last) + 1))
        else:
            pages.add(int(value))
    return sorted(pages)


def crop_box(frame, frames, page, margins):
    """Return the crop box (left, top, right, bottom) around `frame`, stopping before any
    neighbouring plot frame."""
    left, top, right, bottom = frame
    margin_left, margin_top, margin_right, margin_bottom = margins
    x0, y0 = max(0.0, left - margin_left), max(0.0, top - margin_top)
    x1, y1 = min(page[0], right + margin_right), min(page[1], bottom + margin_bottom)
    for other in frames:
        if other is frame:
            continue
        o_left, o_top, o_right, o_bottom = other.bbox
        if min(bottom, o_bottom) - max(top, o_top) > 0:
            if o_left >= right:
                x1 = min(x1, o_left - 2)
            elif o_right <= left:
                x0 = max(x0, o_right + 2)
        if min(right, o_right) - max(left, o_left) > 0:
            if o_top >= bottom:
                y1 = min(y1, o_top - 2)
            elif o_bottom <= top:
                y0 = max(y0, o_bottom + 2)
    return x0, y0, max(x0 + 1.0, x1), max(y0 + 1.0, y1)


def numeric(text):
    """Return the number in a tick label, or None."""


def close_box(left, right, tolerance=1.0):
    """Return True when two bounding boxes are the same within `tolerance`."""
    return all(abs(a - b) < tolerance for a, b in zip(left, right))


def axis_segments(drawings):
    """Return horizontal and vertical segments from every stroked path.

    Poppler may draw a border as one closed rectangle, four separate lines, or a several-point
    path that covers two sides. Splitting every path into axis-aligned segments handles all three.
    """
    horizontal, vertical = [], []
    for d in drawings:
        if not d.stroked or d.width < FRAME_LINE_MIN_WIDTH:
            continue
        for (x0, y0), (x1, y1) in zip(d.points, d.points[1:]):
            if abs(y1 - y0) < 0.7 and abs(x1 - x0) > 40:
                horizontal.append((min(x0, x1), max(x0, x1), (y0 + y1) / 2, d.width))
            elif abs(x1 - x0) < 0.7 and abs(y1 - y0) > 40:
                vertical.append(((x0 + x1) / 2, min(y0, y1), max(y0, y1), d.width))
    return horizontal, vertical


def find_frames(drawings):
    """Return the rectangles that can be plot frames.

    Poppler writes a border as one closed path, as four separate lines, or as several paths that
    each cover two sides. The segment form is common in onsemi datasheets. Candidates are
    largest first, and a rectangle inside an accepted one is ignored.
    """
    frames = []
    for d in drawings:
        if not d.stroked or d.n != 5 or not d.closed or d.width < FRAME_MIN_WIDTH:
            continue
        x0, y0, x1, y1 = d.bbox
        if (x1 - x0) * (y1 - y0) < FRAME_MIN_AREA:
            continue
        if not any(close_box(d.bbox, other.bbox) for other in frames):
            frames.append(d)

    horizontal, vertical = axis_segments(drawings)
    horizontal.sort(key=lambda segment: segment[2])
    candidates = []
    for i, top in enumerate(horizontal):
        for bottom in horizontal[i + 1:]:
            if bottom[2] - top[2] < 60:
                continue
            left = max(top[0], bottom[0])
            right = min(top[1], bottom[1])
            if right - left < 80:
                continue
            has_left = any(abs(v[0] - left) < 2 and v[1] <= top[2] + 2 and v[2] >= bottom[2] - 2
                           for v in vertical)
            has_right = any(abs(v[0] - right) < 2 and v[1] <= top[2] + 2 and v[2] >= bottom[2] - 2
                            for v in vertical)
            if has_left and has_right:
                candidates.append((left, top[2], right, bottom[2]))

    for box in sorted(candidates, key=lambda b: -((b[2] - b[0]) * (b[3] - b[1]))):
        if (box[2] - box[0]) * (box[3] - box[1]) < FRAME_MIN_AREA:
            continue
        if any(other_box[0] - 2 <= box[0] and other_box[1] - 2 <= box[1]
               and other_box[2] + 2 >= box[2] and other_box[3] + 2 >= box[3]
               for other_box in (f.bbox for f in frames)):
            continue
        if any(close_box(box, f.bbox) for f in frames):
            continue
        frames.append(Drawing("none", "none", 0.0, [], box, True, ""))
    return sorted(frames, key=lambda d: (d.bbox[1], d.bbox[0]))


def numeric(text):
    """Return the number in a tick label, or None."""
    text = text.replace("−", "-").replace("–", "-")
    match = VALUE.match(text)
    if not match:
        return None
    try:
        return float(match.group(1)) * SUFFIX[match.group(2)]
    except (ValueError, KeyError):
        return None


@dataclass
class AxisFit:
    """A linear or logarithmic map from page position to an axis value."""

    slope: float
    intercept: float
    residual: float
    scale: str
    span: float

    def value(self, position):
        """Return the axis value at `position`."""
        raw = self.slope * position + self.intercept
        return 10 ** raw if self.scale == "log" else raw

    @property
    def tolerance(self):
        """Return the largest residual accepted for this axis."""
        return max(self.span * 0.02, 0.05)


def least_squares(pairs, transform):
    """Return (slope, intercept, max residual) for transformed values."""
    unique = {}
    for position, value in pairs:
        unique[round(position, 2)] = transform(value)
    pairs = sorted(unique.items())
    if len(pairs) < 2:
        return None
    n = len(pairs)
    sx = sum(p for p, _ in pairs)
    sy = sum(v for _, v in pairs)
    sxx = sum(p * p for p, _ in pairs)
    sxy = sum(p * v for p, v in pairs)
    denominator = n * sxx - sx * sx
    if abs(denominator) < 1e-9:
        return None
    slope = (n * sxy - sx * sy) / denominator
    intercept = (sy - slope * sx) / n
    residual = max(abs(slope * p + intercept - v) for p, v in pairs)
    return slope, intercept, residual


def robust_least_squares(pairs, transform, passes=3):
    """Fit while dropping a single label that sits far off the line, such as merged "45"."""
    current = list(pairs)
    for _ in range(passes):
        result = least_squares(current, transform)
        if result is None or len(current) <= 4:
            return result
        slope, intercept, _ = result
        residuals = [abs(slope * position + intercept - transform(value)) for position, value in current]
        median = sorted(residuals)[len(residuals) // 2]
        worst = max(range(len(residuals)), key=lambda index: residuals[index])
        if residuals[worst] > max(5 * median, 1e-12):
            current.pop(worst)
            continue
        return result
    return least_squares(current, transform)


def fit(pairs):
    """Return an AxisFit, using a log scale when that fits the labels much better."""
    linear = robust_least_squares(pairs, lambda value: value)
    if linear is None:
        return None
    values = [value for _, value in pairs]
    span = max(values) - min(values)
    best = AxisFit(linear[0], linear[1], linear[2], "linear", span)
    if min(values) > 0:
        logarithmic = robust_least_squares(pairs, math.log10)
        if logarithmic is not None:
            log_span = math.log10(max(values)) - math.log10(min(values))
            log_fit = AxisFit(logarithmic[0], logarithmic[1], logarithmic[2], "log", log_span)
            if log_fit.residual < best.residual / 10 and log_fit.residual <= log_fit.tolerance:
                best = log_fit
    return best


def axis_labels(words, frame):
    """Return the x and y tick-label pairs and the fit for each axis."""
    left, top, right, bottom = frame
    x_pairs, y_pairs = [], []
    for word in words:
        value = numeric(word.text)
        if value is None:
            continue
        if bottom + 1 <= word.cy <= bottom + 14 and left - 5 <= word.cx <= right + 5:
            x_pairs.append((word.cx, value))
        if left - 16 <= word.cx <= left - 1 and top - 5 <= word.cy <= bottom + 5:
            y_pairs.append((word.cy, value))
    return x_pairs, y_pairs, fit(x_pairs), fit(y_pairs)


def inside(drawing, frame, slack=2.0):
    """Return True when a drawing's bounds lie inside `frame`."""
    left, top, right, bottom = frame
    x0, y0, x1, y1 = drawing.bbox
    return x0 > left - slack and x1 < right + slack and y0 > top - slack and y1 < bottom + slack


def find_curves(drawings, frame):
    """Return the plotted paths inside a frame, with points outside the plot area clipped.

    A curve often runs past the top or right of the plot and is clipped by the frame when the
    page is drawn. Its path bounding box is then larger than the frame, so testing containment
    would reject a perfectly good curve. Keep the visible points instead.
    """
    left, top, right, bottom = frame
    curves = []
    for d in drawings:
        if not d.stroked or d.n < 2 or d.width < CURVE_MIN_WIDTH:
            continue
        if d.closed and d.n == 5:
            continue  # legend box or the frame itself, never a plotted curve
        if close_box(d.bbox, frame, 1.5):
            continue
        x0, y0, x1, y1 = d.bbox
        if x1 < left - 2 or x0 > right + 2 or y1 < top - 2 or y0 > bottom + 2:
            continue
        points = [
            (x, y) for x, y in d.points
            if left - 0.5 <= x <= right + 0.5 and top - 0.5 <= y <= bottom + 0.5
        ]
        if len(points) < 2:
            continue
        px = [p[0] for p in points]
        py = [p[1] for p in points]
        box = (min(px), min(py), max(px), max(py))
        if d.n == 2 and (abs(box[2] - box[0]) < 2 or abs(box[3] - box[1]) < 2):
            continue  # a gridline, axis or legend sample, not a plotted line
        if max(box[2] - box[0], box[3] - box[1]) < CURVE_MIN_SPAN:
            continue
        curves.append(Drawing(d.stroke, d.fill, d.width, points, box, d.closed, d.path))
    return sorted(curves, key=lambda d: (d.bbox[1], d.bbox[0]))


def legend_labels(drawings, frame, words):
    """Return {stroke: label} read from the short coloured samples in a legend."""
    labels = {}
    for d in drawings:
        if not d.stroked or d.n > 3 or d.width < CURVE_MIN_WIDTH or not inside(d, frame):
            continue
        x0, y0, x1, y1 = d.bbox
        if abs(y1 - y0) > 0.6 or not 8 <= x1 - x0 <= 50:
            continue
        middle = (y0 + y1) / 2
        candidates = sorted(
            (w for w in words if x1 - 1 <= w.x0 <= x1 + 35 and abs(w.cy - middle) < 4),
            key=lambda w: w.x0,
        )
        text, last = "", None
        for word in candidates:
            if last is not None and word.x0 - last > 5:
                break
            text += word.text
            last = word.x1
        if text:
            labels.setdefault(d.stroke, text)
    return labels


def figure_number(words, frame):
    """Return the figure number printed below `frame`, or None."""
    left, top, right, bottom = frame
    nearby = sorted(
        (w for w in words if bottom - 2 <= w.y0 <= bottom + 80 and left - 80 <= w.cx <= right + 30),
        key=lambda w: (w.y0, w.x0),
    )
    for marker in nearby:
        if marker.text not in FIGURE_MARKER:
            continue
        for word in nearby:
            if abs(word.y0 - marker.y0) < 2.5 and 0 < word.x0 - marker.x0 < 45:
                match = re.match(r"^(\d+(?:[-.]\d+)*)[.:]?$", word.text)
                if match:
                    return match.group(1)
    return None


def line_text(words, y0, x0, x1):
    """Return the words on the line at `y0`, sorted across the page."""
    line = [w for w in words if abs(w.y0 - y0) < 2 and x0 <= w.cx <= x1]
    return " ".join(w.text for w in sorted(line, key=lambda w: w.x0))


def read_rows(part):
    """Return the rows of `figures/figures.tsv`, or an empty list."""
    tsv = part / "figures" / "figures.tsv"
    if not tsv.exists():
        return []
    with tsv.open() as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def reference(row):
    """Return the figure reference from a manifest row, accepting the old `figure` key."""
    return (row.get("reference") or row.get("figure") or "").strip()


def reference_number(text):
    """Return a figure number without a leading `Figure`, `Fig.` or `Table` word."""
    return re.sub(r"^(?:figure|fig\.?|table)\s*", "", str(text).strip(), flags=re.IGNORECASE)


def matching_row(rows, page, number):
    """Return the figures.tsv row for a page and figure number."""
    wanted = reference_number(number)
    for row in rows:
        if row.get("page", "").strip() == str(page) and reference_number(reference(row)) == wanted:
            return row
    return None


def output_names(rows, page, number, index):
    """Return (SVG name, CSV name) for a figure."""
    row = matching_row(rows, page, number)
    if row:
        stem = Path(row["file"]).stem
    elif number is not None:
        stem = f"p{page}_fig{number}"
    else:
        stem = f"p{page}_vector{index}"
    return stem + ".svg", stem + "_curves.csv"


def curve_names(curves, labels):
    """Return one name per curve.

    A legend label names every path of that colour, so the two edges of a threshold step stay
    together. An unlabelled colour gets a counter, which keeps two black curves apart.
    """
    names, counts = [], {}
    for curve in curves:
        label = labels.get(curve.stroke)
        if label:
            names.append(label)
            continue
        name = color_name(curve.stroke)
        counts[name] = counts.get(name, 0) + 1
        names.append(name if counts[name] == 1 else f"{name}-{counts[name]}")
    return names


def write_csv(path, curves, names, x_fit, y_fit):
    """Write calibrated curve points to `path`."""
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["curve", "color", "x", "y"])
        for curve, name in zip(curves, names):
            for x, y in curve.points:
                writer.writerow([
                    name, color_name(curve.stroke),
                    f"{x_fit.value(x):.6g}",
                    f"{y_fit.value(y):.6g}",
                ])


def process_page(pdf, page, svg, words, drawings, rows, args):
    """Report on one page and, with --write, write its vector figures."""
    frames = find_frames(drawings)
    if not frames and args.verbose:
        print(f"page {page}: no plot frame")
    written = 0
    for index, frame in enumerate(frames, 1):
        left, top, right, bottom = frame.bbox
        x_pairs, y_pairs, x_fit, y_fit = axis_labels(words, frame.bbox)
        curves = find_curves(drawings, frame.bbox)
        if len(x_pairs) < 3 or len(y_pairs) < 3:
            if args.verbose:
                print(f"page {page}: frame ({left:.1f},{top:.1f})-({right:.1f},{bottom:.1f}) "
                      "has too few tick labels for a graph")
            continue
        if not curves:
            if args.verbose:
                print(f"page {page}: frame ({left:.1f},{top:.1f})-({right:.1f},{bottom:.1f}) has no curves")
            continue
        number = figure_number(words, frame.bbox)
        labels = legend_labels(drawings, frame.bbox, words)
        names = curve_names(curves, labels)
        caption = ""
        for marker in words:
            if (marker.text in FIGURE_MARKER and bottom - 2 <= marker.y0 <= bottom + 80
                    and left - 80 <= marker.cx <= right + 30):
                caption = line_text(words, marker.y0, marker.x0 - 5, right + 30)
                break

        print(f"page {page}: Figure {number if number is not None else '?'}  {caption}")
        print(f"  frame ({left:.1f},{top:.1f})-({right:.1f},{bottom:.1f}), {len(curves)} curves, "
              f"labels: {', '.join(names)}")
        if x_fit and y_fit:
            print(f"  x labels {len(x_pairs)}: {x_fit.scale} fit residual {x_fit.residual:.4g} "
                  f"over span {x_fit.span:.4g}")
            print(f"  y labels {len(y_pairs)}: {y_fit.scale} fit residual {y_fit.residual:.4g} "
                  f"over span {y_fit.span:.4g}")
        else:
            print("  not enough tick labels to calibrate")

        written += 1
        if not args.write:
            continue
        svg_name, csv_name = output_names(rows, page, number, index)
        args.out_dir.mkdir(parents=True, exist_ok=True)
        page_pt = page_box(svg)[2:]
        box = crop_box(
            frame.bbox, frames, page_pt,
            (args.margin_left, args.margin_top, args.margin_right, args.margin_bottom),
        )
        cropped, _ = crop_page_svg(pdf, page, box, page_pt)
        (args.out_dir / svg_name).write_text(cropped)
        print(f"  wrote {args.out_dir / svg_name}")
        if x_fit and y_fit:
            if x_fit.residual <= x_fit.tolerance and y_fit.residual <= y_fit.tolerance:
                write_csv(args.out_dir / csv_name, curves, names, x_fit, y_fit)
                print(f"  wrote {args.out_dir / csv_name}")
            else:
                print("  axis labels do not fit a linear or log scale; CSV skipped")
    return written


def main(part, pages, write, out_dir, margins, verbose):
    """Process the requested pages of one part folder."""
    chipcode = part.name
    pdf = part / f"{chipcode}.pdf"
    if not pdf.exists():
        sys.exit(f"no {pdf}")
    rows = read_rows(part)
    if not pages:
        pages = sorted({int(row["page"]) for row in rows if row.get("page", "").strip().isdigit()})
        if not pages:
            sys.exit("no pages given and no figures.tsv to take them from")
    args = argparse.Namespace(write=write, out_dir=out_dir or part / "figures", verbose=verbose,
                              margin_left=margins[0], margin_top=margins[1],
                              margin_right=margins[2], margin_bottom=margins[3])
    total = 0
    for page in pages:
        svg = page_svg(pdf, page)
        words = page_words(pdf, page)
        drawings = get_drawings(svg)
        total += process_page(pdf, page, svg, words, drawings, rows, args)
    print(f"{chipcode}: {total} vector figures on {len(pages)} page(s)")


if __name__ == "__main__":
    arguments = parse_args()
    main(
        arguments.part, parse_pages(arguments.page or []), arguments.write, arguments.out_dir,
        (arguments.margin_left, arguments.margin_top, arguments.margin_right, arguments.margin_bottom),
        arguments.verbose,
    )
