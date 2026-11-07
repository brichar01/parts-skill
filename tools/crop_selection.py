"""Selection geometry for the interactive crop tool.

A selection is (left, top, right, bottom) in page points, the same frame `crop_page_svg`
takes. Everything here is pure, so the drag rules can be tested without a display.
"""

from pdf_vector_paths import clamp_box

HANDLES = ("nw", "n", "ne", "e", "se", "s", "sw", "w")
MIN_SIZE = 1.0
CURSORS = {
    "nw": "nwse-resize", "se": "nwse-resize", "ne": "nesw-resize", "sw": "nesw-resize",
    "n": "ns-resize", "s": "ns-resize", "e": "ew-resize", "w": "ew-resize",
    "inside": "fleur",
}


def normalize(box, page_width, page_height):
    """Return `box` ordered and clipped to the page."""
    return clamp_box(box, page_width, page_height)


def snap(box):
    """Return `box` snapped the way `crop_page_svg` rounds: whole origin and whole size."""
    left, top, right, bottom = box
    x0, y0 = round(left), round(top)
    return x0, y0, x0 + max(1, round(right - left)), y0 + max(1, round(bottom - top))


def move(box, dx, dy, page_width, page_height):
    """Return `box` moved by (dx, dy), stopped at the page edges."""
    left, top, right, bottom = box
    dx = min(max(dx, -left), page_width - right)
    dy = min(max(dy, -top), page_height - bottom)
    return left + dx, top + dy, right + dx, bottom + dy


def resize(box, handle, x, y, page_width, page_height):
    """Return `box` with the edges named by `handle` moved to (x, y)."""
    left, top, right, bottom = box
    if "w" in handle:
        left = x
    if "e" in handle:
        right = x
    if "n" in handle:
        top = y
    if "s" in handle:
        bottom = y
    return normalize((left, top, right, bottom), page_width, page_height)


def handle_points(box):
    """Return {handle: (x, y)} for the eight resize handles, in page points."""
    left, top, right, bottom = box
    middle_x = (left + right) / 2
    middle_y = (top + bottom) / 2
    return {
        "nw": (left, top), "n": (middle_x, top), "ne": (right, top),
        "e": (right, middle_y), "se": (right, bottom), "s": (middle_x, bottom),
        "sw": (left, bottom), "w": (left, middle_y),
    }


def hit(box, x, y, tolerance):
    """Return the handle under (x, y), "inside" for the body, or None."""
    if box is None:
        return None
    for name, (handle_x, handle_y) in handle_points(box).items():
        if abs(x - handle_x) <= tolerance and abs(y - handle_y) <= tolerance:
            return name
    left, top, right, bottom = box
    if left <= x <= right and top <= y <= bottom:
        return "inside"
    return None


def usable(box):
    """Return True when `box` is at least one point in each direction."""
    return box is not None and box[2] - box[0] >= MIN_SIZE and box[3] - box[1] >= MIN_SIZE


def size_mm(box):
    """Return (width, height) of `box` in millimetres."""
    return (box[2] - box[0]) * 25.4 / 72, (box[3] - box[1]) * 25.4 / 72


def anchor_scroll(anchor, scale, view_x, view_y):
    """Return the scroll offsets that put page point `anchor` under viewport (view_x, view_y)."""
    return anchor[0] * scale - view_x, anchor[1] * scale - view_y
