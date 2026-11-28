"""Extract reading text and page renders from each part datasheet.

Everything lands in the scratch directory: `text_extraction.md` holds the layout text with one
heading per page, plus the raw `pdfimages` output and the page renders. The part folder is
never written, because the folder keeps only the PDF, the summary and the figure crops.

With --renders-only the text is skipped, so a scratch extraction can be kept while the
renders are refreshed.
"""

import argparse
import subprocess
import sys
from pathlib import Path

RENDER_DPI = 100


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("datasheets_dir", type=Path, help="Directory holding one folder per part")
    parser.add_argument("renders_dir", type=Path, help="Scratch directory for renders and raw images")
    parser.add_argument("--force", action="store_true", help="Overwrite existing outputs")
    parser.add_argument("--renders-only", action="store_true", help="Write page renders only, never the text")
    parser.add_argument("--parts", nargs="+", metavar="CHIPCODE", help="Process only these part folders")
    return parser.parse_args()


def extract_text(pdf, chipcode, out_md):
    """Write the layout text of `pdf` as markdown with one heading per page."""
    text = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True, text=True
    ).stdout
    pages = text.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    parts = [f"# {chipcode} text extraction\n\nSource: [{pdf.name}]({pdf.name})\n"]
    for number, page in enumerate(pages, start=1):
        parts.append(f"\n## Page {number}\n\n{page.rstrip()}\n")
    out_md.write_text("".join(parts))
    return len(pages)


def render_pages(pdf, render):
    """Write one PNG per page of `pdf` into `render`. Return the page count."""
    render.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pdftoppm", "-png", "-r", str(RENDER_DPI), str(pdf), str(render / "page")], check=True)
    return len(list(render.glob("page-*.png")))


def main(datasheets_dir, renders_dir, force, renders_only, parts):
    """Extract every part folder under `datasheets_dir`, or only `parts` when given."""
    folders = sorted(p for p in datasheets_dir.iterdir() if p.is_dir())
    if parts:
        missing = set(parts) - {f.name for f in folders}
        if missing:
            sys.exit(f"No part folder for {', '.join(sorted(missing))}")
        folders = [f for f in folders if f.name in parts]
    for folder in folders:
        chipcode = folder.name
        pdf = folder / f"{chipcode}.pdf"
        if not pdf.exists():
            print(f"{chipcode}: no {pdf.name}, skipped", file=sys.stderr)
            continue
        if renders_only:
            print(f"{chipcode}: {render_pages(pdf, renders_dir / chipcode)} renders")
            continue
        out_md = renders_dir / chipcode / "text_extraction.md"
        images = renders_dir / chipcode / "images"
        out_md.parent.mkdir(parents=True, exist_ok=True)
        if out_md.exists() and out_md.stat().st_size > 0 and not force:
            print(f"{chipcode}: already extracted, skipped", file=sys.stderr)
            continue
        pages = extract_text(pdf, chipcode, out_md)
        images.mkdir(parents=True, exist_ok=True)
        subprocess.run(["pdfimages", "-png", "-p", str(pdf), str(images / chipcode)], check=True)
        render_pages(pdf, renders_dir / chipcode)
        count = len(list(images.glob("*.png")))
        print(f"{chipcode}: {pages} pages, {count} images")


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.datasheets_dir, arguments.renders_dir, arguments.force, arguments.renders_only, arguments.parts)
