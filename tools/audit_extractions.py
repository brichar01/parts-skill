"""Audit cleaned datasheet extractions against fresh `pdftotext -layout` output.

Per part: page heading count, size ratio, numbers dropped or added per page, leftover
pdfimages files, figures.tsv rows that name a missing file, and pages that still hold
symbol-font glyphs pdftotext decoded wrongly.

Flags: PAGE-HEADINGS (a page heading is missing or out of order), SHRUNK (under 60% of
the raw text, so check for lost content), NO-TSV (the image pass did not finish).
Dropped numbers are mostly running footers and chart ticks. Added numbers are mostly
reformatting, such as 1013 restored to 10^13. Read the --detail output before trusting either.
"""

import argparse
import csv
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from decode_shifted_labels import leftover_pages, load_dictionary  # noqa: E402

NUMBER = re.compile(r"(?<![\w.])[-+]?\d+(?:\.\d+)?(?![\w.])")
# Symbol-font glyphs that pdftotext decodes wrongly: private-use code points, Ÿ for Ω,
# q for θ in thermal resistance, and W or F after a digit where the PDF prints Ω or µF.
GARBLED = re.compile(r"[-]|Ÿ|\bRq[JC]|\bq[JC][AC]\b|\d ?kW\b|\d ?mF\b")
# A layout-text equation: a right-aligned number "(N)" after a wide gap, or the pieces
# of a tall bracket that pdftotext emits as separate characters.
EQUATION_NUMBER = re.compile(r"\S.*\s{3,}\(\d{1,3}\)\s*$", re.MULTILINE)
BRACKET_PIECES = re.compile(r"[⎛-⎯]|[¨¸©¹][^\n]*[¨¸©¹]")
DISPLAY_MATH = re.compile(r"\$\$.*?\$\$", re.DOTALL)
TEXT_FENCE = re.compile(r"^```text\n.*?^```", re.DOTALL | re.MULTILINE)
INLINE_MATH = re.compile(r"(?<![\\$])\$(?!\$)(.+?)(?<![\\$])\$(?!\$)")
MATHS_CUE = re.compile(r"=|[´×÷√Σ∑]|\s[u]\s|[⎛-⎯]|[¨¸©¹]")
PAGE_HEADING = re.compile(r"^## Page (\d+)\s*$", re.MULTILINE)
RAW_IMAGE = re.compile(r".+-\d{3}-\d{3}\.png$")


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("datasheets_dir", type=Path, help="Directory holding one folder per part")
    parser.add_argument("dictionary", type=Path, help="Word list for the shifted-label check, such as /usr/share/dict/words")
    parser.add_argument("--detail", action="store_true", help="List dropped and added numbers per page")
    return parser.parse_args()


def split_pages(markdown):
    """Return {page number: text} from a `## Page N` markdown file."""
    pieces = PAGE_HEADING.split(markdown)
    return {int(pieces[i]): pieces[i + 1] for i in range(1, len(pieces) - 1, 2)}


def layout_equations(page_text):
    """Return the equation-like lines on a page that are not inside a `$$` block.

    A numbered line counts only when it or one of the three lines above it holds a maths
    cue, which keeps table footnote markers such as "(1) (2) (3)" out.
    """
    lines = DISPLAY_MATH.sub("", page_text).splitlines()
    found = []
    for index, line in enumerate(lines):
        if BRACKET_PIECES.search(line):
            found.append(line)
        elif EQUATION_NUMBER.search(line) and not line.lstrip().startswith("|"):
            window = "\n".join(lines[max(0, index - 3):index + 1])
            if MATHS_CUE.search(window):
                found.append(line)
    return found


def maths_errors(page_text):
    """Return the LaTeX problems on a page: unpaired `$$`, unbalanced braces, maths in a fence."""
    problems = []
    if page_text.count("$$") % 2:
        problems.append("unpaired $$")
    for block in DISPLAY_MATH.findall(page_text) + INLINE_MATH.findall(page_text):
        unescaped = block.replace(r"\{", "").replace(r"\}", "")
        if unescaped.count("{") != unescaped.count("}"):
            problems.append(f"unbalanced braces in {block.strip()[:40]!r}")
    for fence in TEXT_FENCE.findall(page_text):
        if "$$" in fence or re.search(r"\$\\[a-zA-Z]", fence):
            problems.append("LaTeX inside a text fence")
    return problems


def audit_part(folder, detail, dictionary):
    """Print one audit line for `folder`, plus page detail when asked."""
    chipcode = folder.name
    pdf = folder / f"{chipcode}.pdf"
    extraction = folder / f"{chipcode}_textextraction.md"
    if not pdf.exists() or not extraction.exists():
        return
    raw_pages = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True, text=True
    ).stdout.split("\f")
    if raw_pages and not raw_pages[-1].strip():
        raw_pages.pop()
    edited = extraction.read_text()
    edited_pages = split_pages(edited)
    ratio = len(edited) / max(1, sum(len(p) for p in raw_pages))

    dropped_total = added_total = 0
    lines = []
    for number, raw in enumerate(raw_pages, start=1):
        before = set(NUMBER.findall(raw))
        after = set(NUMBER.findall(edited_pages.get(number, "")))
        dropped, added = before - after, after - before
        dropped_total += len(dropped)
        added_total += len(added)
        if detail and (dropped or added):
            lines.append(f"    p{number}: dropped {sorted(dropped)[:15]} added {sorted(added)[:15]}")

    images = folder / "images"
    leftovers = [p.name for p in images.glob("*.png") if RAW_IMAGE.match(p.name)] if images.exists() else []
    broken = []
    tsv = images / "figures.tsv"
    if tsv.exists():
        with tsv.open() as handle:
            broken = [row["file"] for row in csv.DictReader(handle, delimiter="\t") if not (images / row["file"]).exists()]
    shifted_pages, control_pages = leftover_pages(folder, dictionary)
    if detail and shifted_pages:
        lines.append(f"    shifted labels on pages {shifted_pages}")
    if detail and control_pages:
        lines.append(f"    control characters on pages {control_pages}")
    garbled_pages = [n for n, text in edited_pages.items() if GARBLED.search(text)]
    if detail and garbled_pages:
        lines.append(f"    garbled glyphs on pages {garbled_pages}")
    equation_pages = [n for n, text in edited_pages.items() if layout_equations(text)]
    if detail and equation_pages:
        lines.append(f"    layout equations on pages {equation_pages}")
    maths_problems = {n: maths_errors(text) for n, text in edited_pages.items()}
    maths_problems = {n: p for n, p in maths_problems.items() if p}
    if detail:
        lines.extend(f"    p{n}: {'; '.join(p)}" for n, p in maths_problems.items())
    flags = []
    if sorted(edited_pages) != list(range(1, len(raw_pages) + 1)):
        flags.append("PAGE-HEADINGS")
    if ratio < 0.6:
        flags.append("SHRUNK")
    if not tsv.exists():
        flags.append("NO-TSV")
    print(
        f"{chipcode:20} pages {len(edited_pages):3}/{len(raw_pages):3}  size {ratio:4.2f}  "
        f"num-dropped {dropped_total:4}  num-added {added_total:4}  raw-imgs {len(leftovers):2}  "
        f"tsv-broken {len(broken):2}  garbled-pages {len(garbled_pages):3}  "
        f"equation-pages {len(equation_pages):3}  maths-errors {len(maths_problems):2}  "
        f"shifted-pages {len(shifted_pages):3}  control-pages {len(control_pages):3}  {' '.join(flags)}"
    )
    for line in lines:
        print(line)


def main(datasheets_dir, dictionary, detail):
    """Audit every part folder under `datasheets_dir`."""
    words = load_dictionary(dictionary)
    for folder in sorted(p for p in datasheets_dir.iterdir() if p.is_dir()):
        audit_part(folder, detail, words)


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.datasheets_dir, arguments.dictionary, arguments.detail)
