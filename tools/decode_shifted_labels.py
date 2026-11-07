"""Decode chart labels that an unmapped font left shifted by a fixed code-point offset.

Some datasheets draw chart text in a font with no ToUnicode map, usually a CID font with
Identity-H encoding, sometimes a Type 3 font. pdftotext then emits glyph IDs, which sit a
constant below the real characters, for example "7HPSHUDWXUH" for "Temperature" (shift
29, the TrueType glyph order). Digits and punctuation land on control characters. Only
pages that use such a font are examined. Without --apply the script prints what it would
change.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

PAGE_HEADING = re.compile(r"^## Page (\d+)[ \t]*$", re.MULTILINE)
DISPLAY_MATH = re.compile(r"\$\$.*?\$\$", re.DOTALL)
SEGMENT_GAP = re.compile(r"( {2,}|\t)")
CONTROL = re.compile(r"[\x01-\x08\x0b-\x1f]")
# Characters a chart label does not use. A decode that produces them is the wrong font.
UNLIKELY = re.compile(r"[$!@#&*<>?\[\]\\^`{|}~;\"']|::")
# A shifted label cannot hold a character whose real value would sit past "~".
TOO_HIGH = re.compile(r"[b-z{|}~]")
WORD = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])")
SHIFTS = range(1, 64)
MIN_EVIDENCE = 3
MIN_WORD_RATIO = 0.5
MIN_PLAIN_RATIO = 0.75
MIN_PAGE_RATIO = 0.6
MIN_FALLBACK_RATIO = 0.8
# For an unmapped TrueType font pdftotext emits the glyph index. In Mac standard glyph order
# the ASCII glyphs sit 29 below their character codes. Past ASCII, the order is a table:
# 131 to 185 are Mac standard indices, 525 is Omega in Arial's extended set.
TRUETYPE_SHIFT = 29
GLYPH_INDEX = {131: "°", 146: "∞", 147: "±", 148: "≤", 149: "≥", 151: "µ", 185: "π", 525: "Ω"}

PLAIN_PUNCTUATION = set(".,-+/%()°:=±µΩ")


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("datasheets_dir", type=Path, help="Directory holding one folder per part")
    parser.add_argument("dictionary", type=Path, help="Word list, one word per line, such as /usr/share/dict/words")
    parser.add_argument("--apply", action="store_true", help="Write the decoded text back to the extractions")
    return parser.parse_args()


def load_dictionary(path):
    """Return the lower-case words of a word list."""
    return {line.strip().lower() for line in path.read_text(errors="ignore").splitlines() if line.strip()}


def unmapped_font_pages(pdf):
    """Return the page numbers of `pdf` that use a font with no ToUnicode map, or a Type 3 font."""
    pages = int(re.search(r"^Pages:\s+(\d+)", subprocess.run(
        ["pdfinfo", str(pdf)], check=True, capture_output=True, text=True).stdout, re.MULTILINE).group(1))
    found = set()
    for page in range(1, pages + 1):
        fonts = subprocess.run(["pdffonts", "-f", str(page), "-l", str(page), str(pdf)],
                               capture_output=True, text=True, errors="replace").stdout
        rows = fonts.splitlines()[2:]
        if any(re.search(r"\bType 3\b", row) or re.search(r"\s(yes|no)\s+(yes|no)\s+no\s+\d+\s+\d+\s*$", row)
               for row in rows):
            found.add(page)
    return found


def shift_text(text, shift):
    """Return `text` with every shifted character raised by `shift`. Spaces stay spaces.

    pdftotext emits the glyph index itself as the character. At the TrueType shift, an index
    past the ASCII range is mapped through GLYPH_INDEX instead.
    """
    out = []
    for char in text:
        raised = ord(char) + shift
        if char == " ":
            out.append(char)
        elif 32 <= raised <= 126:
            out.append(chr(raised))
        elif shift == TRUETYPE_SHIFT and ord(char) in GLYPH_INDEX:
            out.append(GLYPH_INDEX[ord(char)])
        else:
            out.append(char)
    return "".join(out)


def words(text):
    """Return the alphabetic words of `text`, splitting camel case."""
    return [w.lower() for w in WORD.findall(text)]


def mixed_digits(segment, shift):
    """Return True when a real digit sits beside a shifted digit, as in "100" + "000".

    The two come from different fonts, so no single shift decodes the label.
    """
    for a, b in zip(segment, segment[1:]):
        for real, shifted in ((a, b), (b, a)):
            if real.isdigit() and CONTROL.match(shifted) and shift_text(shifted, shift).isdigit():
                return True
    return False


def plausible(decoded, dictionary):
    """Return True when decoded text reads as a label: printable, mostly alphanumeric, real words."""
    if CONTROL.search(decoded) or UNLIKELY.search(decoded):
        return False
    visible = [c for c in decoded if not c.isspace()]
    if not visible or sum(c.isalnum() or c in PLAIN_PUNCTUATION for c in visible) < MIN_PLAIN_RATIO * len(visible):
        return False
    long_words = [w for w in words(decoded) if len(w) >= 4]
    return not long_words or sum(w in dictionary for w in long_words) >= MIN_WORD_RATIO * len(long_words)


def is_scrambled(segment, shift, dictionary, vocabulary, confirmed=False):
    """Return True when `segment` is a shifted label rather than real text.

    `vocabulary` holds the words of the datasheet's own readable prose, so a pin name such
    as SHDN that happens to decode to a word ("peak") is left alone. On a `confirmed` page,
    one already holding shifted text, a short label may also decode to prose words such as
    "Vdd_IO".
    """
    if not segment.strip() or TOO_HIGH.search(segment) or mixed_digits(segment, shift):
        return False
    decoded_text = shift_text(segment, shift)
    if not plausible(decoded_text, dictionary):
        return False
    if CONTROL.search(segment):
        return True
    known = dictionary | vocabulary if confirmed else dictionary
    shortest = 3 if confirmed else 4
    if sum(c.isalpha() for c in decoded_text) < shortest:
        return False
    decoded = [w for w in words(decoded_text) if len(w) >= (2 if confirmed else 3)]
    original = [w for w in words(segment) if len(w) >= 3]
    return (any(len(w) >= shortest for w in decoded) and all(w in known for w in decoded)
            and not any(w in dictionary or w in vocabulary for w in original))


def prose_vocabulary(markdown):
    """Return the lower-case words of lines that hold lower-case letters, so are readable text."""
    return {w for line in markdown.splitlines() if TOO_HIGH.search(line) for w in words(line)}


def estimate_shift(pages_text, dictionary):
    """Return the shift that turns the control-character segments into words, or None.

    Real text never holds control characters, so only those segments are evidence. A part
    with too few of them that decode to dictionary words is left alone.
    """
    candidates = [s for text in pages_text for line in text.splitlines()
                  for s in SEGMENT_GAP.split(line) if CONTROL.search(s) and not TOO_HIGH.search(s)]
    best, best_score, best_total = None, 0, 0
    for shift in SHIFTS:
        decoded = [w for s in candidates for w in words(shift_text(s, shift)) if len(w) >= 4]
        score = sum(1 for w in decoded if w in dictionary)
        if score > best_score:
            best, best_score, best_total = shift, score, len(decoded)
    # A subset font numbered by first use decodes to a few words by chance at some shift.
    if best_score >= MIN_EVIDENCE and best_score >= MIN_WORD_RATIO * best_total:
        return best
    # Pin and signal names are not dictionary words, so fall back to the TrueType shift when
    # it decodes nearly every control-character segment cleanly.
    clean = [s for s in candidates if plausible(shift_text(s, TRUETYPE_SHIFT), dictionary)]
    if len(candidates) >= MIN_EVIDENCE and len(clean) >= MIN_FALLBACK_RATIO * len(candidates):
        return TRUETYPE_SHIFT
    return None


def decode_page(text, shift, dictionary, vocabulary):
    """Return (decoded text, changes, undecodable) for one page.

    A page is undecodable when fewer than MIN_PAGE_RATIO of its control-character segments
    decode cleanly. That happens when the page uses a second font with its own encoding, so
    the page is returned unchanged rather than half decoded.
    """
    outside = DISPLAY_MATH.sub("", text)
    controlled = [s for line in outside.splitlines() for s in SEGMENT_GAP.split(line) if CONTROL.search(s)]
    clean = [s for s in controlled if is_scrambled(s, shift, dictionary, vocabulary)]
    if controlled and len(clean) < MIN_PAGE_RATIO * len(controlled):
        return text, [], True
    confirmed = bool(clean)
    changes = []

    def fix_line(line):
        parts = SEGMENT_GAP.split(line)
        for index, part in enumerate(parts):
            if index % 2 == 0 and is_scrambled(part, shift, dictionary, vocabulary, confirmed):
                decoded = shift_text(part, shift)
                changes.append((part, decoded))
                parts[index] = decoded
        return "".join(parts)

    pieces, last = [], 0
    for match in DISPLAY_MATH.finditer(text):
        pieces.append("\n".join(fix_line(l) for l in text[last:match.start()].split("\n")))
        pieces.append(match.group(0))
        last = match.end()
    pieces.append("\n".join(fix_line(l) for l in text[last:].split("\n")))
    return "".join(pieces), changes, False


def scan_part(folder, dictionary):
    """Return (shift, {page: (decoded text, changes, undecodable)}, pieces) for one part.

    `pieces` is the extraction split on its page headings, for writing back. Returns None
    when the part has no extraction or no consistent shift.
    """
    chipcode = folder.name
    pdf, extraction = folder / f"{chipcode}.pdf", folder / f"{chipcode}_textextraction.md"
    if not pdf.exists() or not extraction.exists():
        return None
    markdown = extraction.read_text()
    vocabulary = prose_vocabulary(markdown)
    pieces = PAGE_HEADING.split(markdown)
    index = {int(pieces[i]): i + 1 for i in range(1, len(pieces) - 1, 2)}
    targets = sorted(n for n in unmapped_font_pages(pdf) if n in index)
    shift = estimate_shift([pieces[index[n]] for n in targets], dictionary)
    if shift is None:
        return None
    results = {n: decode_page(pieces[index[n]], shift, dictionary, vocabulary) for n in targets}
    return shift, results, pieces, index


def leftover_pages(folder, dictionary):
    """Return (pages with shifted labels left to decode, pages with control characters left).

    The audit uses this. The first list clears with --apply. The second lists text no shift
    can decode, which has to be transcribed from the page render.
    """
    scan = scan_part(folder, dictionary)
    decodable = sorted(n for n, (_, changes, _) in scan[1].items() if changes) if scan else []
    extraction = folder / f"{folder.name}_textextraction.md"
    pages = {}
    if extraction.exists():
        parts = PAGE_HEADING.split(extraction.read_text())
        pages = {int(parts[i]): parts[i + 1] for i in range(1, len(parts) - 1, 2)}
    garbage = sorted(n for n, text in pages.items() if CONTROL.search(DISPLAY_MATH.sub("", text)))
    return decodable, garbage


def decode_part(folder, dictionary, apply):
    """Decode one part's extraction, printing each change. Return the number of changes."""
    scan = scan_part(folder, dictionary)
    if scan is None:
        return 0
    shift, results, pieces, index = scan
    total = 0
    for number, (fixed, changes, undecodable) in results.items():
        if undecodable:
            print(f"{folder.name} p{number}: mixed encoding, left for transcription", file=sys.stderr)
            continue
        pieces[index[number]] = fixed
        for before, after in changes:
            print(f"{folder.name} p{number} shift {shift}: {before.strip()!r} -> {after.strip()!r}")
        total += len(changes)
    if apply and total:
        extraction = folder / f"{folder.name}_textextraction.md"
        extraction.write_text(pieces[0] + "".join(f"## Page {pieces[i]}{pieces[i + 1]}" for i in range(1, len(pieces) - 1, 2)))
    return total


def main(datasheets_dir, dictionary, apply):
    """Decode every part folder under `datasheets_dir`."""
    words_set = load_dictionary(dictionary)
    total = sum(decode_part(f, words_set, apply) for f in sorted(p for p in datasheets_dir.iterdir() if p.is_dir()))
    print(f"{total} segments {'decoded' if apply else 'would be decoded'}", file=sys.stderr)


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.datasheets_dir, arguments.dictionary, arguments.apply)
