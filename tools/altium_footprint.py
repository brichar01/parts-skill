"""Extract a placed Altium footprint from a PcbDoc and dump its pad geometry.

Requires the optional altium-monkey package. Run it with:

    uv run --with altium-monkey python tools/altium_footprint.py ...

The PcbLib is written to the output directory, together with a pad table in millimetres.
"""

import argparse
import csv
import sys
from pathlib import Path


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pcbdoc", type=Path, help="Altium PcbDoc")
    parser.add_argument("--designator", default="U1", help="Component designator")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory")
    return parser.parse_args()


def main(pcbdoc, designator, out_dir):
    """Extract the footprint and write the pad table."""
    from altium_monkey import AltiumPcbDoc, PadShape

    board = AltiumPcbDoc.from_file(pcbdoc)
    component = next((c for c in board.components if c.designator == designator), None)
    if component is None:
        raise SystemExit(f"no component with designator {designator}")
    if not component.footprint:
        raise SystemExit(f"component {designator} has no footprint name")

    out_dir.mkdir(parents=True, exist_ok=True)
    combined = board.extract_pcblib(out_dir / "all_footprints.PcbLib")
    split = combined.split(out_dir / "split")
    source = split.get(component.footprint)
    if source is None:
        raise SystemExit(f"footprint {component.footprint} was not extracted")

    target = out_dir / f"{component.footprint}.PcbLib"
    target.write_bytes(source.read_bytes())

    library = next(f for f in combined.footprints if f.name == component.footprint)
    rows = []
    for pad in sorted(library.pads, key=lambda item: item.designator):
        rows.append(
            {
                "pad": pad.designator,
                "x_mm": f"{pad.x_mils * 0.0254:.4f}",
                "y_mm": f"{pad.y_mils * 0.0254:.4f}",
                "width_mm": f"{pad.top_width / 10000 * 0.0254:.4f}",
                "height_mm": f"{pad.top_height / 10000 * 0.0254:.4f}",
                "shape": PadShape(pad.top_shape).name.lower(),
                "layer": pad.layer,
                "corner_radius_percent": pad.corner_radius_percent_exact or 0,
            }
        )

    table = out_dir / "land-pattern.tsv"
    with table.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)

    print(f"{designator}: {component.footprint}, {len(rows)} pads")
    print(target)
    print(table)


if __name__ == "__main__":
    arguments = parse_args()
    main(arguments.pcbdoc, arguments.designator, arguments.out_dir)
    sys.exit(0)
