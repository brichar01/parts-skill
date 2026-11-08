"""Convert fixed-width `text` fences to Markdown tables.

Datasheet layout tables use aligned columns. This tool reads each fenced block, finds the
header row, derives column boundaries from its runs of two or more spaces, and splits every
row at those boundaries. A continuation line with an empty first column is appended to the
previous row, so wrapped descriptions stay with their row.

Blocks that do not look like a table are left as fences and reported.
"""

import argparse
import re
import sys
from pathlib import Path

FENCE = re.compile(r"```text\n(.*?)\n```", re.DOTALL)
GAP = re.compile(r" {2,}")
LABELS = re.compile(
    r"(?<![A-Za-z0-9])(Value ID|Base address|Bit number|Instance|Register|Offset|"
    r"Description|Symbol|Min\.|Typ\.|Max\.|Unit|ID|R/W|Field|Value|Comment|Parameter|"
    r"Conditions|Bit|Reset)(?![A-Za-z0-9])"
)


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path, help="Markdown files to convert in place")
    return parser.parse_args()


def starts(header):
    """Return the column start positions of a header line."""
    found = [match.start() for match in LABELS.finditer(header)]
    if len(found) >= 2:
        return found
    found = [0]
    found.extend(match.end() for match in GAP.finditer(header))
    return found


def cells(line, columns):
    """Return the stripped cells of `line` at `columns`."""
    values = []
    for index, start in enumerate(columns):
        end = columns[index + 1] if index + 1 < len(columns) else len(line)
        values.append(line[start:end].strip() if start < len(line) else "")
    return values


def alpha_cells(line):
    """Return the number of gap-separated cells containing a letter."""
    cells = [part.strip() for part in re.split(r" {2,}", line.strip()) if part.strip()]
    return sum(any(character.isalpha() for character in cell) for cell in cells), len(cells)


def header_line(lines):
    """Return the index of the most header-like line, or None."""
    best, score = None, 0
    for index, line in enumerate(lines):
        found = len(LABELS.findall(line))
        if found > score and len(starts(line)) >= 2:
            best, score = index, found
    if best is not None and score >= 2:
        return best
    for index, line in enumerate(lines):
        letters, count = alpha_cells(line)
        if count >= 3 and letters >= 2:
            return index
    for index, line in enumerate(lines):
        if LABELS.search(line) and len(starts(line)) >= 2:
            return index
    return None


def markdown(header, rows):
    """Return a Markdown table for `header` and `rows`."""
    width = len(header)
    output = ["| " + " | ".join(cell.replace("|", r"\|") for cell in header) + " |"]
    output.append("|" + "|".join("---" for _ in header) + "|")
    for row in rows:
        row = (row + [""] * width)[:width]
        output.append("| " + " | ".join(cell.replace("|", r"\|") for cell in row) + " |")
    return "\n".join(output)


def register_rows(lines, header_line_text):
    """Return rows for a register field table, preserving wrapped cells."""
    columns = starts(header_line_text)
    for _ in range(len(columns), 6):
        columns.append(len(header_line_text))
    rows = []
    for line in lines:
        if not line.strip():
            continue
        parts = cells(line, columns[:6])
        field_id, access, field, value_id, value, detail = parts
        if field_id:
            if value_id and not value:
                field += value_id
                value_id = ""
            rows.append([field_id, access, field, value_id, value, detail])
        elif access and not value_id:
            if rows:
                rows[-1][1] = (rows[-1][1] + " " + access).strip()
                if detail:
                    rows[-1][5] = (rows[-1][5] + " " + detail).strip()
        elif field and not value_id:
            if rows:
                rows[-1][2] = (rows[-1][2] + " " + field).strip()
                if detail:
                    rows[-1][5] = (rows[-1][5] + " " + detail).strip()
        elif value_id and not value and not detail and rows:
            rows[-1][2] += value_id
        elif value_id:
            rows.append(["", "", "", value_id, value, detail])
        elif rows:
            if value:
                rows[-1][4] = (rows[-1][4] + " " + value).strip()
            if detail:
                rows[-1][5] = (rows[-1][5] + " " + detail).strip()
    return rows


def convert_block(block):
    """Return (Markdown table, None) or (None, reason)."""
    lines = [line for line in block.splitlines() if line.strip()]
    index = header_line(lines)
    if index is None:
        return None, "no header row"
    columns = starts(lines[index])
    header = cells(lines[index], columns)
    if len(header) < 2:
        return None, "fewer than two columns"
    if "Field" in header and "Value ID" in header:
        rows = register_rows(lines[index + 1:], lines[index])
        if not rows:
            return None, "no data rows"
        return markdown(["ID", "R/W", "Field", "Value ID", "Value", "Description"], rows), None
    rows = []
    for line in lines[index + 1:]:
        values = cells(line, columns)
        if not values[0] and rows:
            for cell, value in enumerate(values):
                if value:
                    rows[-1][cell] = (rows[-1][cell] + " " + value).strip()
            continue
        rows.append(values)
    if not rows:
        return None, "no data rows"
    return markdown(header, rows), None


def convert(text):
    """Return (converted text, converted count, skipped reasons)."""
    converted, skipped = 0, []

    def replace(match):
        nonlocal converted
        table, reason = convert_block(match.group(1))
        if table is None:
            skipped.append(reason)
            return match.group(0)
        converted += 1
        return table

    return FENCE.sub(replace, text), converted, skipped


def main(files):
    """Convert each file in place and print the result."""
    for path in files:
        text, converted, skipped = convert(path.read_text())
        path.write_text(text)
        print(f"{path}: {converted} table(s), {len(skipped)} left fenced")
        for reason in sorted(set(skipped)):
            print(f"  left fenced: {reason}")


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.files)
    sys.exit(0)
