"""Join continuation lines into the preceding Markdown list item.

The layout extractor often leaves a wrapped list item on two lines:

    - Operating
    voltage up to 5.5 V

This tool joins the continuation into one item. It stops at a blank line, a heading, a
fence, a table, a caption, or a new list item, so it never swallows the next paragraph.
"""

import argparse
import sys
from pathlib import Path

STOP = ("#", "|", "```", "Figure ", "Table ", "Note:", "•", "- ")


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path, help="Markdown files to join in place")
    return parser.parse_args()


def join(text):
    """Return `text` with list-item continuations joined."""
    lines = text.splitlines()
    result = []
    in_fence = False
    index = 0
    changed = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("```"):
            result.append(line)
            in_fence = not in_fence
            index += 1
            continue
        if in_fence or not line.startswith("- "):
            result.append(line)
            index += 1
            continue
        item = [line[2:].strip()]
        index += 1
        while index < len(lines):
            following = lines[index]
            if not following.strip():
                break
            if following.lstrip().startswith(STOP):
                break
            item.append(following.strip())
            index += 1
            changed += 1
        result.append("- " + " ".join(item))
    result = tighten(result)
    return "\n".join(result) + "\n", changed


def tighten(lines):
    """Remove blank lines that separate consecutive list items."""
    tightened = []
    for index, line in enumerate(lines):
        if line or not tightened or not tightened[-1].startswith("- "):
            tightened.append(line)
            continue
        following = index + 1
        while following < len(lines) and not lines[following]:
            following += 1
        if following < len(lines) and lines[following].startswith("- "):
            continue
        tightened.append(line)
    return tightened


def main(files):
    """Join each file in place and print the count."""
    for path in files:
        text = path.read_text()
        joined, changed = join(text)
        path.write_text(joined)
        print(f"{path}: {changed} continuation line(s)")


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.files)
    sys.exit(0)
