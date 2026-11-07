"""Check a part summary against the summary brief and its own extraction.

Reports structure problems, citations that point outside the datasheet, table numbers that do
not appear on any page the row cites, and tables the index cannot read. Run it from the
datasheets directory. Exits non-zero when it finds an error.
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_index import extract_parameters, extract_pins, plain, split_pages  # noqa: E402

REQUIRED = {1: "Overview", 2: "Absolute maximum ratings and recommended operating conditions",
            3: "Electrical characteristics", 4: "Pin functions", 5: "Typical application and supporting circuitry",
            8: "Review checklist"}
OPTIONAL = {6: "Communications interface", 7: "Bring-up procedure", 9: "Datasheet inconsistencies and gaps"}
VALUE_COLUMNS = {"min", "typ", "nom", "max", "value", "rating"}
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])")
# On the page a number is often glued to its unit or symbol, as in "8MHz" or "VOUT5".
PAGE_NUMBER = re.compile(r"(?<![\d.])\d+(?:\.\d+)?")
LINK = re.compile(r"\]\(([^)#]+)#page=(\d+)\)")
UNIT_SPELLINGS = re.compile(r"(?<![A-Za-z])\d+\s?(uA|uF|uH|uV|us|kOhm|MOhm|Ohm)\b|\+/-|(?<![A-Za-z\d])\d+\s+C\b(?!/)")
# A page with less text than this is a drawing, so a number read off it cannot be checked.
MIN_PAGE_TEXT = 300


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("parts", nargs="+", type=Path, help="Part folders, such as TPS55287RYQR")
    return parser.parse_args()


def appears(value, numbers):
    """Return True when `value` is on the page, allowing trailing zeros and a unit prefix change.

    "1.024" matches "1.0240", and "2000" (V) matches "2" (kV).
    """
    return any(round(value * scale, 9) in numbers for scale in (1, 1e-3, 1e3, 1e-6, 1e6))


def check_part(folder):
    """Return (errors, warnings) for one part's summary."""
    chipcode = folder.name
    summary_path = folder / f"{chipcode}_summary.md"
    extraction_path = folder / f"{chipcode}_textextraction.md"
    if not summary_path.exists():
        return [f"no {summary_path.name}"], []
    if not extraction_path.exists():
        return [f"no {extraction_path.name} to check against"], []
    summary = summary_path.read_text()
    # Thousands separators differ between datasheet and summary, so compare without them.
    pages = {n: re.sub(r"(?<=\d),(?=\d{3})", "", plain(t)) for n, t in split_pages(extraction_path.read_text()).items()}
    errors, warnings = [], []

    if not summary.startswith(f"# {chipcode} summary"):
        errors.append(f"first line is not '# {chipcode} summary'")
    if not re.search(r'^Source: ".+?"', summary, re.MULTILINE):
        errors.append('no `Source: "<title>"` line with the title in double quotes')
    if re.search(r"^Board:", summary, re.MULTILINE):
        errors.append("a `Board:` line: a summary names no board, designator or net")

    sections = [(int(n), name.strip()) for n, name in re.findall(r"^## (\d+)\. (.+)$", summary, re.MULTILINE)]
    numbers = [n for n, _ in sections]
    if numbers != sorted(numbers) or len(set(numbers)) != len(numbers):
        errors.append(f"section numbers out of order or repeated: {numbers}")
    for number, name in {**REQUIRED, **OPTIONAL}.items():
        found = dict(sections).get(number)
        if found is None and number in REQUIRED:
            errors.append(f"missing section '## {number}. {name}'")
        elif found is not None and found != name:
            errors.append(f"section {number} is '{found}', expected '{name}'")

    for target, page in LINK.findall(summary):
        if target != f"{chipcode}.pdf":
            errors.append(f"citation points at {target}, not {chipcode}.pdf")
        elif int(page) not in pages:
            errors.append(f"citation to page {page}, but the datasheet has {len(pages)} pages")

    for match in UNIT_SPELLINGS.finditer(summary):
        warnings.append(f"ASCII unit spelling {match.group(0)!r}: use µ, Ω, °C and ±")
        break

    header = None
    for line in summary.splitlines():
        if not line.startswith("|"):
            header = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if re.match(r"^:?-{3,}", cells[0]):
            continue
        if header is None:
            header = [c.lower().strip(" *.") for c in cells]
            continue
        cited = [int(p) for _, p in LINK.findall(line)]
        if "source" in header and not cited and not re.search(r"not stated", line, re.IGNORECASE):
            warnings.append(f"table row without a citation: {line[:90]}")
        if not cited:
            continue
        cited_text = " ".join(pages.get(p, "") for p in cited)
        cited_numbers = {round(float(n), 9) for n in PAGE_NUMBER.findall(cited_text)}
        for index, name in enumerate(header):
            if name in VALUE_COLUMNS and index < len(cells):
                for value in NUMBER.findall(re.sub(r"(?<=\d),(?=\d{3})", "", plain(cells[index]))):
                    if appears(float(value), cited_numbers):
                        continue
                    message = f"{value} ({name}) not found on cited page(s) {cited}: {line[:80]}"
                    if len(cited_text) < MIN_PAGE_TEXT * len(cited):
                        warnings.append(message + " (drawing page, check the render)")
                    else:
                        errors.append(message)

    parameters = list(extract_parameters(chipcode, summary))
    pins = list(extract_pins(chipcode, summary))
    if not parameters:
        errors.append("the index reads no parameters: check the Min/Typ/Max/Unit table headers")
    if not pins and 4 in numbers:
        errors.append("the index reads no pins: the pin table's first header cell must be 'Pin'")
    return errors, warnings


def main(parts):
    """Check each part and print its problems. Exit 1 when any part has an error."""
    failed = False
    for folder in parts:
        errors, warnings = check_part(folder)
        status = "OK" if not errors else f"{len(errors)} errors"
        print(f"{folder.name}: {status}, {len(warnings)} warnings")
        for error in errors:
            print(f"  error: {error}")
        for warning in warnings[:15]:
            print(f"  warning: {warning}")
        if len(warnings) > 15:
            print(f"  ... {len(warnings) - 15} more warnings")
        failed = failed or bool(errors)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.parts)
