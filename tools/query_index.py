"""Query the datasheet index that build_index.py writes.

Every result carries a citation, `<chipcode>/<chipcode>.pdf#page=N`, relative to the datasheets
directory. Use it to open the PDF page, or `page` to read the cleaned text of that page.
"""

import argparse
import re
import sqlite3
import sys
from pathlib import Path

SCOPES = {
    "summary": ("summary_fts", "heading", 2),
    "pages": ("pages_fts", "page", 2),
    "tables": ("tables_fts", "caption", 3),
    "equations": ("equations_fts", "number", 3),
    "figures": ("figures_fts", "file", 3),
}
PREFIX = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6, "G": 1e9}


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("database", type=Path, help="Index written by build_index.py")
    # Every option exists on every command, so main can take them all as named parameters.
    parser.set_defaults(query=None, part=None, category=None, manufacturer=None, text=None, scope="all", limit=5,
                        raw=False, section=None, page=None, to=None, heading=None, kind=None, max_below=None,
                        min_above=None, name=None, number=None, table_id=None)
    commands = parser.add_subparsers(dest="command", required=True)

    command = commands.add_parser("parts", help="List parts, optionally filtered")
    command.add_argument("--category", help="Category, such as ldo, rs485, mosfet_n")
    command.add_argument("--manufacturer", help="Manufacturer substring")
    command.add_argument("--text", help="Substring of title or package")

    command = commands.add_parser("search", help="Full-text search, summaries ranked first")
    command.add_argument("query", help="Words to find. All must match unless --raw")
    command.add_argument("--part", help="Limit to one chip code")
    command.add_argument("--scope", choices=["all", *SCOPES], default="all")
    command.add_argument("--limit", type=int, default=5, help="Hits per scope")
    command.add_argument("--raw", action="store_true", help="Pass the query to FTS5 unchanged (OR, NEAR, prefix*)")

    command = commands.add_parser("summary", help="Print a part's curated summary, or one section of it")
    command.add_argument("part")
    command.add_argument("--section", help="Section heading substring, such as 'pin' or 'electrical'")

    command = commands.add_parser("page", help="Print the cleaned text of a page or page range")
    command.add_argument("part")
    command.add_argument("page", type=int)
    command.add_argument("--to", type=int, help="Last page of a range")

    command = commands.add_parser("section", help="Print an extraction section by heading")
    command.add_argument("part")
    command.add_argument("heading", help="Heading substring, such as '7.3' or 'Feature Description'")

    command = commands.add_parser("param", help="Look up curated parameters from the summaries")
    command.add_argument("query", nargs="+", help="One or more symbols (exact, any case) or name substrings. "
                         "Rows matching any of them are kept, so list the synonyms: IQ quiescent 'supply current'")
    command.add_argument("--part")
    command.add_argument("--kind", choices=["abs_max", "recommended", "electrical", "thermal", "other"])
    command.add_argument("--max-below", help="Keep rows whose max is at most this, such as 100u or 5")
    command.add_argument("--min-above", help="Keep rows whose min is at least this")

    command = commands.add_parser("pins", help="Look up pins")
    command.add_argument("--part")
    command.add_argument("--name", help="Pin name substring, such as EN or SDA")

    command = commands.add_parser("figures", help="Find figure images")
    command.add_argument("--part")
    command.add_argument("--kind", help="graph, pinout, package, land_pattern, block, timing, schematic, photo, other")
    command.add_argument("--query", help="Caption words")

    command = commands.add_parser("equations", help="Find equations, printed as LaTeX")
    command.add_argument("--part")
    command.add_argument("--number", help="Equation number, such as 3 or 1-1")
    command.add_argument("--query", help="Words from the equation or the text before it")

    command = commands.add_parser("tables", help="List tables, or print one with --id")
    command.add_argument("--part")
    command.add_argument("--query", help="Caption or content words")
    command.add_argument("--id", dest="table_id", type=int, help="Print the table with this id")

    command = commands.add_parser("sql", help="Run a read-only SQL query")
    command.add_argument("query")

    commands.add_parser("schema", help="Print the database schema")
    return parser.parse_args()


# ------------------------------------------------------------------------------- Helpers -------------------------------------------------------------------------------


def cite(chipcode, page):
    """Return the citation for a page of a part's datasheet."""
    return f"{chipcode}/{chipcode}.pdf#page={page}" if page else f"{chipcode}/{chipcode}.pdf"


def fts_query(text, raw):
    """Return an FTS5 query that requires every word of `text`, unless `raw`."""
    if raw:
        return text
    words = re.findall(r"[\w.µΩ°±/-]+", text)
    return " ".join('"' + w.replace('"', '""') + '"' for w in words)


def si_value(text):
    """Return a number from text such as 100u, 2.5k or 5."""
    match = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*([pnuµmkMG]?)\s*\w*\s*", text)
    if not match:
        sys.exit(f"Cannot read a value from {text!r}. Use a number with an optional prefix, such as 100u")
    return float(match.group(1)) * PREFIX.get(match.group(2), 1)


def require_part(db, part):
    """Exit with the closest matches when `part` is not an indexed chip code."""
    if db.execute("SELECT 1 FROM parts WHERE chipcode = ?", (part,)).fetchone():
        return
    close = [r[0] for r in db.execute("SELECT chipcode FROM parts WHERE chipcode LIKE ?", (f"%{part[:5]}%",))]
    sys.exit(f"No part {part!r}." + (f" Did you mean: {', '.join(close)}" if close else " Run `parts` for the list."))


def print_rows(rows, columns):
    """Print rows as tab-separated lines under a header."""
    print("\t".join(columns))
    for row in rows:
        print("\t".join("" if v is None else str(v) for v in row))


# ------------------------------------------------------------------------------- Commands -------------------------------------------------------------------------------


def parts(db, category, manufacturer, text):
    """List parts matching the filters."""
    sql = "SELECT chipcode, category, manufacturer, package, title FROM parts WHERE 1=1"
    args = []
    if category:
        sql += " AND category = ?"
        args.append(category)
    if manufacturer:
        sql += " AND manufacturer LIKE ?"
        args.append(f"%{manufacturer}%")
    if text:
        sql += " AND (title LIKE ? OR package LIKE ?)"
        args += [f"%{text}%"] * 2
    print_rows(db.execute(sql + " ORDER BY chipcode", args), ["chipcode", "category", "manufacturer", "package", "title"])


def search(db, query, part, scope, limit, raw):
    """Print full-text hits per scope, summaries first."""
    match = fts_query(query, raw)
    if not match:
        sys.exit("Empty query")
    for name in SCOPES if scope == "all" else [scope]:
        table, locator, column = SCOPES[name]
        page_expr = "NULL" if name == "summary" else "page"
        sql = (f"SELECT chipcode, {locator}, {page_expr}, snippet({table}, {column}, '[', ']', '…', 14) "
               f"FROM {table} WHERE {table} MATCH ?")
        args = [match]
        if part:
            sql += " AND chipcode = ?"
            args.append(part)
        try:
            hits = db.execute(sql + " ORDER BY bm25(" + table + ") LIMIT ?", args + [limit]).fetchall()
        except sqlite3.OperationalError as error:
            sys.exit(f"Bad query {match!r}: {error}")
        if not hits:
            continue
        print(f"== {name}")
        for chipcode, where, page, snippet in hits:
            label = f"{chipcode} § {where}" if name == "summary" else cite(chipcode, page)
            if name == "equations" and where:
                label += f" eq ({where})"
            if name == "figures":
                label += f" {where}"
            text = re.sub(r"\s+", " ", snippet).strip()
            print(f"{label}\n    {text}")


def summary(db, part, section):
    """Print a part's summary sections."""
    require_part(db, part)
    sql = "SELECT heading, body FROM summary_sections WHERE chipcode = ?"
    args = [part]
    if section:
        sql += " AND heading LIKE ?"
        args.append(f"%{section}%")
    rows = db.execute(sql + " ORDER BY rowid", args).fetchall()
    if not rows:
        sys.exit(f"No summary section matching {section!r} for {part}")
    for heading, body in rows:
        print(body.strip() if heading == "Preamble" else f"## {heading}\n{body.rstrip()}\n")


def show_page(db, part, first, last):
    """Print the cleaned text of a page range."""
    require_part(db, part)
    rows = db.execute("SELECT page, text FROM pages WHERE chipcode = ? AND page BETWEEN ? AND ? ORDER BY page",
                      (part, first, last or first)).fetchall()
    if not rows:
        sys.exit(f"{part} has no page {first}")
    for number, text in rows:
        print(f"## Page {number}  ({cite(part, number)})\n{text.strip()}\n")


def show_section(db, part, heading):
    """Print an extraction section, up to the next section the index records at the same or higher level."""
    require_part(db, part)
    found = db.execute("SELECT rowid, heading, level, page_start FROM sections WHERE chipcode = ? AND heading LIKE ? "
                       "ORDER BY rowid LIMIT 1", (part, f"%{heading}%")).fetchone()
    if not found:
        sys.exit(f"No section matching {heading!r} in {part}. Try `search --part {part}`")
    rowid, title, level, start = found
    following = db.execute("SELECT heading, page_start FROM sections WHERE chipcode = ? AND rowid > ? AND level <= ? "
                           "ORDER BY rowid LIMIT 1", (part, rowid, level)).fetchone()
    end = following[1] if following else db.execute("SELECT max(page) FROM pages WHERE chipcode = ?", (part,)).fetchone()[0]
    out, inside = [], False
    for number, text in db.execute("SELECT page, text FROM pages WHERE chipcode = ? AND page BETWEEN ? AND ? ORDER BY page",
                                   (part, start, end)):
        for line in text.splitlines():
            mark = re.match(r"^#{3,6}\s+(.+)$", line)
            if mark and not inside and mark.group(1).strip().startswith(title[:40]):
                inside = True
            elif mark and inside and following and mark.group(1).strip().startswith(following[0][:40]):
                print(f"{title}  ({cite(part, start)} to page {number})\n" + "\n".join(out))
                return
            if inside:
                out.append(line)
        if inside:
            out.append(f"<!-- end of page {number} -->")
    print(f"{title}  ({cite(part, start)} to page {end})\n" + "\n".join(out))


def param(db, terms, part, kind, max_below, min_above):
    """Print curated parameters matching any of `terms`, each a symbol or a name substring."""
    match = " OR ".join(["(lower(symbol) = lower(?) OR name LIKE ? OR symbol LIKE ?)"] * len(terms))
    sql = f"SELECT chipcode, kind, symbol, name, condition, min, typ, max, unit, page FROM parameters WHERE ({match})"
    args = [value for term in terms for value in (term, f"%{term}%", f"%{term}%")]
    if part:
        sql += " AND chipcode = ?"
        args.append(part)
    if kind:
        sql += " AND kind = ?"
        args.append(kind)
    if max_below:
        sql += " AND max_si IS NOT NULL AND max_si <= ?"
        args.append(si_value(max_below))
    if min_above:
        sql += " AND min_si IS NOT NULL AND min_si >= ?"
        args.append(si_value(min_above))
    rows = [(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], cite(r[0], r[9]))
            for r in db.execute(sql + " ORDER BY chipcode, kind", args)]
    print_rows(rows, ["chipcode", "kind", "symbol", "name", "condition", "min", "typ", "max", "unit", "source"])


def pins(db, part, name):
    """Print pins matching the filters."""
    sql = "SELECT chipcode, package, pin, name, type, description, page FROM pins WHERE 1=1"
    args = []
    if part:
        require_part(db, part)
        sql += " AND chipcode = ?"
        args.append(part)
    if name:
        sql += " AND (name LIKE ? OR pin = ?)"
        args += [f"%{name}%", name]
    rows = [(*r[:6], cite(r[0], r[6])) for r in db.execute(sql + " ORDER BY chipcode, rowid", args)]
    print_rows(rows, ["chipcode", "table", "pin", "name", "type", "description", "source"])


def figures(db, part, kind, query):
    """Print figure image paths matching the filters."""
    if query:
        sql = ("SELECT f.chipcode, f.file, f.page, f.figure, f.kind, f.caption FROM figures_fts x "
               "JOIN figures f ON f.file = x.file WHERE figures_fts MATCH ?")
        args = [fts_query(query, False)]
    else:
        sql, args = "SELECT chipcode, file, page, figure, kind, caption FROM figures f WHERE 1=1", []
    if part:
        sql += " AND f.chipcode = ?"
        args.append(part)
    if kind:
        sql += " AND f.kind = ?"
        args.append(kind)
    rows = [(r[1], r[2], r[3], r[4], r[5]) for r in db.execute(sql + " ORDER BY f.chipcode, f.page", args)]
    print_rows(rows, ["image", "page", "figure", "kind", "caption"])


def equations(db, part, number, query):
    """Print equations as LaTeX with their citations."""
    if query:
        sql = ("SELECT e.chipcode, e.page, e.number, e.latex FROM equations_fts x JOIN equations e "
               "ON e.chipcode = x.chipcode AND e.page = x.page AND e.number IS x.number WHERE equations_fts MATCH ?")
        args = [fts_query(query, False)]
    else:
        sql, args = "SELECT chipcode, page, number, latex FROM equations e WHERE 1=1", []
    if part:
        sql += " AND e.chipcode = ?"
        args.append(part)
    if number:
        sql += " AND e.number = ?"
        args.append(number)
    seen = set()
    for chipcode, number_, latex, page_ in ((r[0], r[2], r[3], r[1]) for r in db.execute(sql + " ORDER BY 1, 2", args)):
        if (chipcode, latex) in seen:
            continue
        seen.add((chipcode, latex))
        print(f"{cite(chipcode, page_)}" + (f" eq ({number_})" if number_ else "") + f"\n$$\n{latex}\n$$\n")


def tables(db, part, query, table_id):
    """List table captions, or print one table."""
    if table_id is not None:
        row = db.execute("SELECT chipcode, page, caption, markdown FROM tables WHERE rowid = ?", (table_id,)).fetchone()
        if not row:
            sys.exit(f"No table with id {table_id}")
        print(f"{row[2] or '(no caption)'}  ({cite(row[0], row[1])})\n\n{row[3]}")
        return
    if query:
        sql = ("SELECT t.rowid, t.chipcode, t.page, t.caption FROM tables_fts x JOIN tables t ON t.rowid = x.rowid "
               "WHERE tables_fts MATCH ?")
        args = [fts_query(query, False)]
    else:
        sql, args = "SELECT t.rowid, t.chipcode, t.page, t.caption FROM tables t WHERE 1=1", []
    if part:
        sql += " AND t.chipcode = ?"
        args.append(part)
    rows = [(r[0], cite(r[1], r[2]), r[3]) for r in db.execute(sql + " ORDER BY t.chipcode, t.page", args)]
    print_rows(rows, ["id", "source", "caption"])


def run_sql(database, query):
    """Run a read-only query and print the rows."""
    db = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        cursor = db.execute(query)
    except sqlite3.Error as error:
        sys.exit(f"SQL error: {error}")
    print_rows(cursor.fetchall(), [d[0] for d in cursor.description or []])


def main(database, command, query=None, part=None, category=None, manufacturer=None, text=None, scope="all",
         limit=5, raw=False, section=None, page=None, to=None, heading=None, kind=None, max_below=None,
         min_above=None, name=None, number=None, table_id=None):
    """Run one query command against `database`. The keyword arguments are the command's options."""
    if not database.exists():
        sys.exit(f"No index at {database}. Build it with tools/build_index.py")
    if command == "sql":
        run_sql(database, query)
        return
    db = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    if command == "schema":
        for (sql,) in db.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name NOT LIKE '%fts_%'"):
            print(sql + ";\n")
        return
    handlers = {
        "parts": lambda: parts(db, category, manufacturer, text),
        "search": lambda: search(db, query, part, scope, limit, raw),
        "summary": lambda: summary(db, part, section),
        "page": lambda: show_page(db, part, page, to),
        "section": lambda: show_section(db, part, heading),
        "param": lambda: param(db, query, part, kind, max_below, min_above),
        "pins": lambda: pins(db, part, name),
        "figures": lambda: figures(db, part, kind, query),
        "equations": lambda: equations(db, part, number, query),
        "tables": lambda: tables(db, part, query, table_id),
    }
    handlers[command]()


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.database, arguments.command, query=arguments.query, part=arguments.part,
         category=arguments.category, manufacturer=arguments.manufacturer, text=arguments.text,
         scope=arguments.scope, limit=arguments.limit, raw=arguments.raw, section=arguments.section,
         page=arguments.page, to=arguments.to, heading=arguments.heading, kind=arguments.kind,
         max_below=arguments.max_below, min_above=arguments.min_above, name=arguments.name,
         number=arguments.number, table_id=arguments.table_id)
