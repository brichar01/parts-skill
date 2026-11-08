"""Dump the text cells of an XLSX workbook as TSV.

Uses only the standard library. Empty cells are emitted as empty fields so the column
positions stay readable.
"""

import argparse
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("workbook", type=Path, help="XLSX file")
    parser.add_argument("--sheet", help="Only dump this sheet name")
    return parser.parse_args()


def shared_strings(archive):
    """Return the shared string table."""
    try:
        root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
    except KeyError:
        return []
    return ["".join(node.itertext()) for node in root.findall("m:si", NS)]


def sheet_names(archive):
    """Return [(name, path)] in workbook order."""
    workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
    rels = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    targets = {
        rel.get("Id"): rel.get("Target") for rel in rels
    }
    sheets = []
    for sheet in workbook.findall("m:sheets/m:sheet", NS):
        rel = sheet.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        target = targets[rel].lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        sheets.append((sheet.get("name"), target))
    return sheets


def column_index(reference):
    """Return the zero-based column of an A1 cell reference."""
    letters = re.match(r"[A-Z]+", reference).group(0)
    value = 0
    for letter in letters:
        value = value * 26 + ord(letter) - ord("A") + 1
    return value - 1


def dump_sheet(archive, path, strings):
    """Yield rows of cell values."""
    root = ElementTree.fromstring(archive.read(path))
    for row in root.findall("m:sheetData/m:row", NS):
        cells = {}
        for cell in row.findall("m:c", NS):
            index = column_index(cell.get("r"))
            kind = cell.get("t")
            if kind == "inlineStr":
                value = "".join(cell.find("m:is", NS).itertext())
            else:
                node = cell.find("m:v", NS)
                if node is None:
                    value = ""
                elif kind == "s":
                    value = strings[int(node.text)]
                else:
                    value = node.text or ""
            cells[index] = value.replace("\t", " ").replace("\n", " ")
        if cells:
            width = max(cells) + 1
            yield [cells.get(index, "") for index in range(width)]


def main(workbook, only):
    """Dump the workbook."""
    with zipfile.ZipFile(workbook) as archive:
        strings = shared_strings(archive)
        for name, path in sheet_names(archive):
            if only and name != only:
                continue
            print(f"## {name}")
            for row in dump_sheet(archive, path, strings):
                print("\t".join(row))
            print()


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.workbook, arguments.sheet)
    sys.exit(0)
