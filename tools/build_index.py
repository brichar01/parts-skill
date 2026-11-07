"""Build the SQLite search index for the datasheet collection.

Reads every part folder (summary, text extraction, figures.tsv) and writes one database with
full-text search over summaries, pages, tables, equations and figure captions, plus structured
tables for parameters, pins and sections. The folders are the source of truth: the database is
dropped and rebuilt on every run.
"""

import argparse
import csv
import json
import re
import sqlite3
import sys
from pathlib import Path

PAGE_HEADING = re.compile(r"^## Page (\d+)[ \t]*$", re.MULTILINE)
PAGE_LINK = re.compile(r"#page=(\d+)")
# Underscores and carets outside LaTeX are content, as in VBAT_DCDC or 10^6, so only math is stripped.
MATH = re.compile(r"\$\$.*?\$\$|\$[^$\n]+\$", re.DOTALL)
MARKDOWN_ESCAPE = re.compile(r"\\([^\w\s])")
# summary_brief.md requires these words at the start of the section 2 lead-in lines.
LEAD_IN = re.compile(r"(absolute maximum|recommended operating|thermal)", re.IGNORECASE)
DISPLAY_MATH = re.compile(r"\$\$(.*?)\$\$", re.DOTALL)
TAG = re.compile(r"\\tag\{([^}]*)\}")
TABLE_SEPARATOR = re.compile(r"^\|\s*:?-{3,}")
CAPTION = re.compile(r"^\*{0,2}\s*(TABLE|Table)\s+[\w.-]+", re.IGNORECASE)
NUMBER = re.compile(r"^[−–-]?\s*\d+(?:\.\d+)?|^[+±]\s*\d+(?:\.\d+)?")

SCHEMA = """
CREATE TABLE parts (
    chipcode TEXT PRIMARY KEY, manufacturer TEXT, title TEXT, category TEXT, package TEXT,
    pages INTEGER, source_line TEXT,
    md_tables INTEGER, fenced_blocks INTEGER, equations INTEGER, figures INTEGER
);
CREATE TABLE pages (chipcode TEXT, page INTEGER, text TEXT, PRIMARY KEY (chipcode, page));
CREATE TABLE sections (chipcode TEXT, heading TEXT, level INTEGER, page_start INTEGER, page_end INTEGER);
CREATE TABLE summary_sections (chipcode TEXT, heading TEXT, body TEXT, pages TEXT);
CREATE TABLE parameters (
    chipcode TEXT, kind TEXT, section TEXT, symbol TEXT, name TEXT, condition TEXT,
    min TEXT, typ TEXT, max TEXT, unit TEXT,
    min_si REAL, typ_si REAL, max_si REAL, si_unit TEXT, page INTEGER, raw TEXT
);
CREATE TABLE pins (chipcode TEXT, package TEXT, pin TEXT, name TEXT, type TEXT, description TEXT, page INTEGER);
CREATE TABLE figures (chipcode TEXT, file TEXT, page INTEGER, figure TEXT, caption TEXT, kind TEXT, origin TEXT);
CREATE TABLE equations (chipcode TEXT, page INTEGER, number TEXT, latex TEXT, context TEXT);
CREATE TABLE tables (chipcode TEXT, page INTEGER, caption TEXT, markdown TEXT);
CREATE VIRTUAL TABLE summary_fts USING fts5(chipcode UNINDEXED, heading, body, tokenize='porter unicode61');
CREATE VIRTUAL TABLE pages_fts USING fts5(chipcode UNINDEXED, page UNINDEXED, body, tokenize='porter unicode61');
CREATE VIRTUAL TABLE tables_fts USING fts5(chipcode UNINDEXED, page UNINDEXED, caption, body, tokenize='porter unicode61');
CREATE VIRTUAL TABLE equations_fts USING fts5(chipcode UNINDEXED, page UNINDEXED, number UNINDEXED, body, tokenize='porter unicode61');
CREATE VIRTUAL TABLE figures_fts USING fts5(chipcode UNINDEXED, page UNINDEXED, file UNINDEXED, caption, tokenize='porter unicode61');
CREATE INDEX parameters_symbol ON parameters (symbol);
CREATE INDEX parameters_part ON parameters (chipcode, kind);
CREATE INDEX pins_name ON pins (name);
"""

# First match wins, so the specific categories come before the general ones. Matched against
# the title first, then the overview, so a passing mention ("logic level", "reset") in a long
# overview does not decide it.
CATEGORIES = [
    ("ideal_diode", r"ideal diode|smart diode|reverse polarity protection"),
    ("charger", r"charge controller|charger"),
    ("buck_boost", r"buck-boost"),
    ("buck", r"buck|step-down"),
    ("ldo", r"\bldo\b|low.dropout|linear regulator|voltage regulator"),
    ("reference", r"voltage reference|\breference\b"),
    ("usb_bridge", r"usb.to|usb bridge"),
    ("io_expander", r"i/o expander|port expander"),
    ("current_sense", r"current.sense|current.shunt|power monitor"),
    ("supervisor", r"supervisor|reset (ic|circuit|generator)|smart reset|push-button|voltage detector"),
    ("opamp", r"op amp|operational amplifier"),
    ("rs485", r"rs-?485|rs-?422"),
    ("analog_switch", r"analog switch|spdt|spst"),
    ("led_driver", r"led driver|led controller"),
    ("led", r"\bled\b|chip led"),
    ("mcu", r"microcontroller|\bmcu\b|cortex"),
    ("gnss", r"gnss|gps"),
    ("sensor", r"sensor|barometer|pressure|thermometer"),
    ("flash", r"flash|eeprom"),
    ("adc", r"analog.to.digital|\badc\b"),
    ("mosfet_n", r"n-channel"),
    ("mosfet_p", r"p-channel"),
    ("tvs", r"\btvs\b|transient voltage suppress"),
    ("esd", r"\besd\b|surge protection|diode array"),
    ("transistor", r"transistor|npn|pnp"),
    ("diode", r"schottky|rectifier|diode"),
    ("logic", r"buffer|\bgate\b|logic"),
    ("amplifier", r"amplifier"),
]
# Case-sensitive. The Source line decides first, then the most frequent name in the datasheet.
MANUFACTURERS = [
    ("Texas Instruments", r"Texas Instruments|www\.ti\.com|\bTI\b"),
    ("onsemi", r"onsemi|ON Semiconductor"),
    ("Microchip", r"Microchip"),
    ("Diodes Incorporated", r"Diodes Incorporated|www\.diodes\.com"),
    ("STMicroelectronics", r"STMicroelectronics|www\.st\.com"),
    ("NXP", r"\bNXP\b"),
    ("Vishay", r"Vishay|VISHAY"),
    ("Bourns", r"Bourns|BOURNS"),
    ("Goford", r"Goford|GOFORD"),
    ("Lite-On", r"LITE-?ON|Lite-?On"),
    ("Quectel", r"Quectel"),
    ("Macronix", r"Macronix|MACRONIX"),
    ("Analog Devices", r"Analog Devices|Maxim Integrated|www\.analog\.com"),
    ("Panjit", r"PANJIT|Panjit"),
    ("Littelfuse", r"Littelfuse"),
    ("Ezurio", r"Ezurio|EZURIO"),
]
PREFIX = {"p": 1e-12, "n": 1e-9, "µ": 1e-6, "μ": 1e-6, "u": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6, "G": 1e9}
BASE_UNITS = ["V", "A", "W", "Ω", "Hz", "F", "H", "s", "°C", "dB", "%", "ppm", "bps", "B"]
FIGURE_KINDS = [
    ("land_pattern", r"land pattern|footprint|solder pad|pad layout|stencil|mounting pad"),
    ("package", r"package|outline|dimension|marking|tape|reel"),
    ("pinout", r"pinout|pin configuration|pin assignment|pin diagram|pin functions|top view"),
    ("block", r"block diagram|functional diagram|simplified schematic"),
    ("timing", r"timing|waveform|sequence|transient"),
    ("schematic", r"application|schematic|circuit|layout example|test circuit"),
    ("graph", r"\bvs\.?\b|versus|characteristic|curve|response|vs "),
    # Discrete-part graphs are often captioned with the quantity alone, such as "Gate Charge".
    ("graph", r"capacitance|resistance|charge|safe operat|derating|impedance|leakage|forward|reverse|"
              r"gain|noise|drift|efficiency|regulation|threshold|dissipation|temperature|frequency|"
              r"current|voltage|power"),
    ("photo", r"photo|3d view"),
]
LATEX_SYMBOLS = {
    r"\mu": "µ", r"\Omega": "Ω", r"\theta": "θ", r"\leq": "≤", r"\geq": "≥", r"\pm": "±",
    r"\times": "×", r"\approx": "≈", r"\gg": "≫", r"\ll": "≪", r"\Delta": "Δ", r"\pi": "π",
    r"\Sigma": "Σ", r"\sqrt": "√", r"^\circ": "°", r"\circ": "°", r"\alpha": "α", r"\beta": "β",
}


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("datasheets_dir", type=Path, help="Directory holding one folder per part")
    parser.add_argument("database", type=Path, help="SQLite file to write. It is replaced on every run")
    return parser.parse_args()


# ------------------------------------------------------------------------------- Text helpers -------------------------------------------------------------------------------


def plain(text):
    """Return `text` with LaTeX and markdown links reduced to plain characters, for search."""
    text = re.sub(r"\s*\(\[[^\]]*\]\([^)]*\)\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    for command, char in LATEX_SYMBOLS.items():
        text = text.replace(command, char)
    text = re.sub(r"\\(text|mathrm|mathit|operatorname)\{([^}]*)\}", r"\2", text)
    text = re.sub(r"\\tag\{[^}]*\}|\\(left|right|,|;|quad|frac)", " ", text)
    text = MATH.sub(plain_math, text)
    return MARKDOWN_ESCAPE.sub(r"\1", text)


def plain_math(match):
    r"""Return one LaTeX span without its markup, keeping escaped underscores such as `t_{ON\_MIN}`."""
    return re.sub(r"[${}_^\\]", "", match.group(0).replace(r"\_", "\0")).replace("\0", "_")


def split_pages(markdown):
    """Return {page: body} for a `## Page N` markdown text."""
    pieces = PAGE_HEADING.split(markdown)
    return {int(pieces[i]): pieces[i + 1] for i in range(1, len(pieces) - 1, 2)}


def table_rows(lines):
    """Return the cells of each row of a markdown table, separator row removed."""
    rows = []
    for line in lines:
        if TABLE_SEPARATOR.match(line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        rows.append(cells)
    return rows


def markdown_tables(text):
    """Yield (start line index, table lines) for each markdown table in `text`."""
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        if lines[index].lstrip().startswith("|") and index + 1 < len(lines) and TABLE_SEPARATOR.match(lines[index + 1].lstrip()):
            end = index
            while end < len(lines) and lines[end].lstrip().startswith("|"):
                end += 1
            yield index, lines, [l.strip() for l in lines[index:end]]
            index = end
        else:
            index += 1


def first_page(text):
    """Return the first `#page=N` cited in `text`, or None."""
    match = PAGE_LINK.search(text)
    return int(match.group(1)) if match else None


def classify(text, rules, default):
    """Return the label of the first rule whose pattern matches `text`, ignoring case."""
    for label, pattern in rules:
        if re.search(pattern, text, re.IGNORECASE):
            return label
    return default


def manufacturer_of(source, full_text):
    """Return the manufacturer the Source line names, else the one the datasheet names most."""
    for label, pattern in MANUFACTURERS:
        if re.search(pattern, source or ""):
            return label
    counts = {label: len(re.findall(pattern, full_text)) for label, pattern in MANUFACTURERS}
    best = max(counts, key=counts.get)
    return best if counts[best] else None


# ------------------------------------------------------------------------------- Values -------------------------------------------------------------------------------


def to_si(value, unit):
    """Return (SI value, SI unit) for a table cell and its unit, or (None, None)."""
    value = plain(value or "").replace("−", "-").replace("–", "-").strip()
    match = NUMBER.match(value)
    if not match or re.fullmatch(r"[-–—]+", value):
        return None, None
    number = float(re.sub(r"[\s+±]", "", match.group(0)).replace("−", "-").replace("–", "-"))
    unit = plain(unit or "").strip()
    for base in sorted(BASE_UNITS, key=len, reverse=True):
        if unit == base:
            return number, base
        if unit.endswith(base) and unit[: -len(base)] in PREFIX:
            return number * PREFIX[unit[: -len(base)]], base
    return None, None


def column(header, *names):
    """Return the index of the first header cell that starts with one of `names`, or None."""
    for index, cell in enumerate(header):
        cell = cell.lower().strip(" *.")
        if any(cell.startswith(name) for name in names):
            return index
    return None


# ------------------------------------------------------------------------------- Summary -------------------------------------------------------------------------------


def summary_sections(summary):
    """Yield (heading, body) for each `## ` section of a summary, preamble as "Preamble"."""
    parts = re.split(r"^## (.+)$", summary, flags=re.MULTILINE)
    yield "Preamble", parts[0]
    for index in range(1, len(parts) - 1, 2):
        yield parts[index].strip(), parts[index + 1]


def summary_facts(summary):
    """Return the part-level facts a summary states: source line, package."""
    source = re.search(r"^Source:\s*(.+)$", summary, re.MULTILINE)
    package = re.search(r"^\|\s*Package[^|]*\|\s*([^|]+)\|", summary, re.MULTILINE)
    return (source.group(1).strip() if source else None,
            plain(package.group(1)).strip() if package else None)


def summary_rows(summary):
    """Yield (section heading, lead-in, header, rows, fallback page) for every markdown table in a summary.

    The lead-in is the line directly above the table when it starts with "Absolute maximum",
    "Recommended operating" or "Thermal", and the section heading otherwise.
    The fallback page is the last page cited between the section heading and the table, for
    rows that cite no page of their own.
    """
    heading = ""
    for start, lines, table in markdown_tables(summary):
        above = []
        lead = None
        for line in reversed(lines[:start]):
            above.append(line)
            if line.startswith("#"):
                heading = line.lstrip("#").strip()
                break
            if lead is None and line.strip():
                lead = line if LEAD_IN.match(line) else ""
        cited = PAGE_LINK.findall("\n".join(reversed(above)))
        rows = table_rows(table)
        if len(rows) > 1:
            yield heading, lead or heading, rows[0], rows[1:], int(cited[-1]) if cited else None


def parameter_kind(lead):
    """Return the parameter kind a table's lead-in line or section heading implies."""
    lowered = lead.lower()
    if "absolute" in lowered:
        return "abs_max"
    if "recommended" in lowered:
        return "recommended"
    if "thermal" in lowered:
        return "thermal"
    if "electrical" in lowered or "characteristic" in lowered:
        return "electrical"
    return "other"


def extract_parameters(chipcode, summary):
    """Yield parameter rows from the limit and characteristic tables of a summary."""
    for heading, lead, header, rows, fallback in summary_rows(summary):
        unit_col = column(header, "unit")
        value_cols = [column(header, name) for name in ("min", "typ", "max")]
        value_col = column(header, "value", "rating")
        if unit_col is None or (all(c is None for c in value_cols) and value_col is None):
            continue
        symbol_col = column(header, "symbol", "sym")
        name_col = column(header, "parameter", "characteristic", "item", "description")
        condition_col = column(header, "test condition", "condition")
        nom_col = column(header, "nom")
        for row in rows:
            cell = lambda i: row[i] if i is not None and i < len(row) else ""
            minimum, typical, maximum = (cell(c) for c in value_cols)
            if not typical and nom_col is not None:
                typical = cell(nom_col)
            if value_col is not None and not (minimum or typical or maximum):
                typical = cell(value_col)
            unit = cell(unit_col)
            si = [to_si(v, unit) for v in (minimum, typical, maximum)]
            si_unit = next((u for _, u in si if u), None)
            yield (chipcode, parameter_kind(lead), heading, plain(cell(symbol_col)), plain(cell(name_col)),
                   plain(cell(condition_col)), minimum, typical, maximum, plain(unit),
                   si[0][0], si[1][0], si[2][0], si_unit, first_page(" ".join(row)) or fallback, " | ".join(row))


def extract_pins(chipcode, summary):
    """Yield pin rows from the pin tables of a summary."""
    for heading, _, header, rows, fallback in summary_rows(summary):
        if not header or not header[0].lower().startswith("pin"):
            continue
        name_col = column(header, "name", "signal")
        type_col = column(header, "type", "i/o", "direction")
        description_col = column(header, "description", "function")
        for row in rows:
            cell = lambda i: row[i] if i is not None and i < len(row) else ""
            yield (chipcode, heading, plain(row[0]), plain(cell(name_col)), plain(cell(type_col)),
                   plain(cell(description_col)), first_page(" ".join(row)) or fallback)


# ------------------------------------------------------------------------------- Extraction -------------------------------------------------------------------------------


def heading_level(hashes, heading):
    """Return a heading's depth: from its numbering ("6.3.1" is 3) when it has one, else its hashes.

    Clean-up passes do not keep markdown depth consistent, so numbering is the better signal.
    """
    numbered = re.match(r"^(\d+(?:\.\d+)*)\.?\s", heading)
    return numbered.group(1).count(".") + 1 if numbered else len(hashes) - 2


def extract_sections(chipcode, pages):
    """Yield (chipcode, heading, level, page_start, page_end) for every `###` heading."""
    headings = [(number, heading_level(m.group(1), m.group(2)), m.group(2).strip())
                for number, text in sorted(pages.items())
                for m in re.finditer(r"^(#{3,6})\s+(.+)$", text, re.MULTILINE)]
    last_page = max(pages) if pages else 0
    for index, (number, level, heading) in enumerate(headings):
        following = [n for n, l, _ in headings[index + 1:] if l <= level]
        end = following[0] if following else last_page
        yield chipcode, plain(heading), level, number, max(number, end)


def extract_tables(chipcode, pages):
    """Yield (chipcode, page, caption, markdown) for every markdown table in the extraction."""
    for number, text in sorted(pages.items()):
        for start, lines, table in markdown_tables(text):
            caption = ""
            for line in reversed(lines[max(0, start - 4):start]):
                stripped = line.strip()
                if CAPTION.match(stripped) or stripped.startswith("**") or stripped.startswith("#"):
                    caption = plain(stripped.strip("*# "))
                    break
            yield chipcode, number, caption, "\n".join(table)


def extract_equations(chipcode, pages):
    """Yield (chipcode, page, number, latex, context) for every `$$` block."""
    for number, text in sorted(pages.items()):
        for match in DISPLAY_MATH.finditer(text):
            latex = match.group(1).strip()
            tag = TAG.search(latex)
            before = text[max(0, match.start() - 400):match.start()]
            context = re.sub(r"\s+", " ", plain(before)).strip()[-250:]
            yield chipcode, number, tag.group(1) if tag else None, latex, context


def extract_figures(chipcode, folder):
    """Yield figure rows from a part's figures.tsv, with a kind guessed from caption and name."""
    tsv = folder / "images" / "figures.tsv"
    if not tsv.exists():
        return
    with tsv.open() as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            caption = row.get("caption") or ""
            kind = classify(f"{caption} {row.get('file', '')}", FIGURE_KINDS, "other")
            page = int(row["page"]) if (row.get("page") or "").isdigit() else None
            yield (chipcode, f"{chipcode}/images/{row['file']}", page, row.get("figure") or None,
                   caption, kind, row.get("origin"))


# ------------------------------------------------------------------------------- Build -------------------------------------------------------------------------------


def index_part(db, folder):
    """Index one part folder. Return the chip code, or None when the folder is not a part."""
    chipcode = folder.name
    extraction = folder / f"{chipcode}_textextraction.md"
    summary_path = folder / f"{chipcode}_summary.md"
    if not extraction.exists():
        return None
    pages = split_pages(extraction.read_text())
    summary = summary_path.read_text() if summary_path.exists() else ""
    source, package = summary_facts(summary)
    title_match = re.search(r'"([^"]+)"', source or "")
    title = title_match.group(1) if title_match else (source or "").split(",")[0]
    overview = next((body for heading, body in summary_sections(summary) if "overview" in heading.lower()), "")
    if not title.strip():
        sentence = re.search(r"^[A-Z][^|\n]*?\.(?=\s|$)", overview.strip(), re.MULTILINE)
        title = re.sub(r"\s*\(\[.*", "", sentence.group(0)) if sentence else chipcode
    manufacturer = manufacturer_of(source, "\n".join(pages.values()))
    category = classify(title, CATEGORIES, None) or classify(overview[:1500], CATEGORIES, "other")

    db.executemany("INSERT INTO pages VALUES (?, ?, ?)", [(chipcode, n, t) for n, t in pages.items()])
    db.executemany("INSERT INTO pages_fts VALUES (?, ?, ?)", [(chipcode, n, plain(t)) for n, t in pages.items()])
    db.executemany("INSERT INTO sections VALUES (?, ?, ?, ?, ?)", list(extract_sections(chipcode, pages)))
    for heading, body in summary_sections(summary):
        cited = sorted({int(p) for p in PAGE_LINK.findall(body)})
        db.execute("INSERT INTO summary_sections VALUES (?, ?, ?, ?)", (chipcode, heading, body, json.dumps(cited)))
        db.execute("INSERT INTO summary_fts VALUES (?, ?, ?)", (chipcode, heading, plain(body)))
    db.executemany(f"INSERT INTO parameters VALUES ({', '.join('?' * 16)})", list(extract_parameters(chipcode, summary)))
    db.executemany("INSERT INTO pins VALUES (?, ?, ?, ?, ?, ?, ?)", list(extract_pins(chipcode, summary)))
    figures = list(extract_figures(chipcode, folder))
    db.executemany("INSERT INTO figures VALUES (?, ?, ?, ?, ?, ?, ?)", figures)
    db.executemany("INSERT INTO figures_fts VALUES (?, ?, ?, ?)", [(f[0], f[2], f[1], f[4]) for f in figures])
    equations = list(extract_equations(chipcode, pages))
    db.executemany("INSERT INTO equations VALUES (?, ?, ?, ?, ?)", equations)
    db.executemany("INSERT INTO equations_fts VALUES (?, ?, ?, ?)",
                   [(e[0], e[1], e[2], f"{e[4]} {plain(e[3])}") for e in equations])
    tables = list(extract_tables(chipcode, pages))
    db.executemany("INSERT INTO tables VALUES (?, ?, ?, ?)", tables)
    db.executemany("INSERT INTO tables_fts VALUES (?, ?, ?, ?)", [(t[0], t[1], t[2], plain(t[3])) for t in tables])
    fenced = sum(text.count("```text") for text in pages.values())
    db.execute(f"INSERT INTO parts VALUES ({', '.join('?' * 11)})",
               (chipcode, manufacturer, plain(title).strip(), category, package, len(pages), source,
                len(tables), fenced, len(equations), len(figures)))
    return chipcode


def main(datasheets_dir, database):
    """Rebuild `database` from every part folder under `datasheets_dir`."""
    staging = database.with_suffix(database.suffix + ".building")
    staging.unlink(missing_ok=True)
    db = sqlite3.connect(staging)
    db.executescript(SCHEMA)
    indexed = [index_part(db, folder) for folder in sorted(p for p in datasheets_dir.iterdir() if p.is_dir())]
    db.commit()
    counts = {name: db.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
              for name in ("parts", "pages", "parameters", "pins", "figures", "equations", "tables", "sections")}
    db.close()
    staging.replace(database)
    print(f"indexed {sum(1 for c in indexed if c)} parts into {database}: "
          + ", ".join(f"{v} {k}" for k, v in counts.items()), file=sys.stderr)


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.datasheets_dir, arguments.database)
