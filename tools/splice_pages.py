"""Splice rebuilt page ranges back into a text extraction.

Each range file holds consecutive `## Page N` sections. The splice is refused when a range
file's pages do not match the extraction's, and every page is checked for numbers that the
rebuild dropped. Without --apply the script only reports.
"""

import argparse
import re
import sys
from pathlib import Path

PAGE_HEADING = re.compile(r"^## Page (\d+)[ \t]*$", re.MULTILINE)
NUMBER = re.compile(r"(?<![\w.])[-+]?\d+(?:\.\d+)?(?![\w.])")


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("extraction", type=Path, help="The `<C>_textextraction.md` to update")
    parser.add_argument("ranges", type=Path, nargs="+", help="Range files of rebuilt pages")
    parser.add_argument("--apply", action="store_true", help="Write the spliced extraction")
    return parser.parse_args()


def split(markdown):
    """Return (preamble, {page: body}) for a `## Page N` markdown text."""
    pieces = PAGE_HEADING.split(markdown)
    return pieces[0], {int(pieces[i]): pieces[i + 1] for i in range(1, len(pieces) - 1, 2)}


def main(extraction, ranges, apply):
    """Check each range against the extraction, report dropped numbers, and splice on --apply."""
    preamble, pages = split(extraction.read_text())
    replaced = {}
    for path in ranges:
        _, rebuilt = split(path.read_text())
        numbers = sorted(rebuilt)
        if not numbers or numbers != list(range(numbers[0], numbers[-1] + 1)) or not set(numbers) <= set(pages):
            sys.exit(f"{path}: pages {numbers[:1]}..{numbers[-1:]} are not a consecutive run of extraction pages")
        if set(numbers) & set(replaced):
            sys.exit(f"{path}: overlaps another range")
        replaced.update(rebuilt)
    problems = 0
    for number in sorted(replaced):
        dropped = set(NUMBER.findall(pages[number])) - set(NUMBER.findall(replaced[number]))
        if dropped:
            problems += 1
            print(f"p{number}: dropped {sorted(dropped)[:20]}")
    print(f"{len(replaced)} pages checked, {problems} with dropped numbers", file=sys.stderr)
    if apply:
        pages.update(replaced)
        body = "".join(f"## Page {n}{pages[n]}" for n in sorted(pages))
        if not body.endswith("\n"):
            body += "\n"
        extraction.write_text(preamble + body)
        print(f"wrote {extraction}", file=sys.stderr)


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.extraction, arguments.ranges, arguments.apply)
