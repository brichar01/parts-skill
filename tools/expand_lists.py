"""Expand inline bullet runs into Markdown unordered lists.

A layout extraction often collapses a bullet list into one line:

    Features: • One • Two • Three

This tool turns it into a lead-in line followed by `-` items. It leaves fenced blocks,
Markdown tables and existing list items alone. It only changes bullets, never text.
"""

import argparse
import sys
from pathlib import Path


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path, help="Markdown files to expand in place")
    return parser.parse_args()


def expand(text):
    """Return `text` with inline bullet runs expanded."""
    lines = []
    in_fence = False
    changed = 0
    for line in text.splitlines():
        if line.startswith("```"):
            lines.append(line)
            in_fence = not in_fence
            continue
        if in_fence or line.lstrip().startswith(("|", "•", "- ")):
            lines.append(line)
            continue
        if "•" not in line:
            lines.append(line)
            continue
        parts = [part.strip() for part in line.split("•")]
        lead = parts[0]
        items = [part for part in parts[1:] if part]
        if not items:
            lines.append(line)
            continue
        if lead:
            lines.append(lead)
            lines.append("")
        lines.extend(f"- {item}" for item in items)
        changed += 1
    return "\n".join(lines) + "\n", changed


def main(files):
    """Expand each file in place and print the count."""
    for path in files:
        text = path.read_text()
        expanded, changed = expand(text)
        path.write_text(expanded)
        print(f"{path}: {changed} inline list(s)")


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.files)
    sys.exit(0)
