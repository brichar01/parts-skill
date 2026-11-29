---
name: parts-skill
description: Add one part from its datasheet: figure snips, KiCad symbol and footprint, FluidCAD 3D model, and the parts catalogue entry, all in the house style.
---

# Add a part

One orderable part number `<pn>`, one datasheet at `parts/<pn>/<pn>.pdf`, five outputs: snips,
symbol, footprint, model, catalogue entry. The datasheet is the only source, and page N is PDF
page N. KiCad work runs on the workspace nightly (`just base kicad`), never the host KiCad.
Library contents go through the KiCad MCP, the model through the FluidCAD MCP; if a tool does
not answer, stop and say which.

## Snips

`parts/<pn>/figures/p<page>_<slug>.svg`, or `.png` for a scan. Three kinds only:

- typical application circuit, with every external component and its value
- recommended land pattern, showing every dimension the footprint uses
- package drawing, only when a body dimension is printed nowhere else

Crop them from the PDF with any viewer, at the page's own geometry: vector crops for vector
artwork, raster only for a scanned page. Graphs, curves, block diagrams and timing diagrams
are not kept.

## Symbol

`kicad-libs/libs/benri-projects/benri-projects.kicad_sym`, one entry per part.

Name it with the manufacturer code, a hyphen, the base part number: `TI-TPS55287`. The code
is 4 to 7 characters; drop order-only suffixes (reel, tray); add `_Variant` only when needed.

House style:

- 100 mil pin pitch on the 50 mil grid, imperial only
- one rectangle for the body, pin names inside and pin numbers outside, power and ground on
  the sides the existing house symbols use
- pin electrical type and graphic style from the datasheet pin table
- Value is the orderable part number, Footprint `benri-projects:<footprint>`, Datasheet the
  URL rather than the local PDF; Description, Keywords and Footprint filters filled
- Reference and Value clear of the body and of each other, hidden fields below them; set the
  positions in the create call, because IPC cannot move a field afterwards
- passives carry Value, Tolerance, Power and Temperature Coefficient as relevant; capacitors
  add Voltage Rating and Capacitor Type; chip parts use imperial case codes

`create_library_symbol` (refuses an existing name), then `open_library_item`, then
`write_symbol_items`, then read back with `get_symbol_items`.

## Footprint

`kicad-libs/libs/benri-projects/benri-projects.pretty/<name>.kicad_mod`.

A manufacturer-specific footprint is the manufacturer code, the MFR package code and the
density letter, for example `TI-DBV0006A_R`; replace spaces with underscores, and use the
part number when there is no package code. A generic one is family, imperial case or pitch,
body, height in 0.01 mm, pin count and density, for example `RESC_0402X35_N`. The description
starts with the package type and pin count.

Land pattern and style:

- the vendor's recommended land pattern, numbered pads, IPC-7351 zero orientation
- silk: maximum body dimensions, 0.2 mm line, not over pads (keep 0.15 mm clear), visible
  after placement; 0.5 mm pin 1 dot, 1.0 mm on connectors
- assembly: maximum dimensions excluding lead protrusions, 0.1 mm line; designator centred,
  Arial, 1.0 mm high; 0.5 mm pin 1 dot
- centre: two intersecting lines 1.0 mm long and 0.1 mm wide on the Component Center layer
- courtyard: body and pads plus 0.25 mm excess, 0.05 mm line
- mask: rule expansion, never 0; keep solder mask dams at least 0.10 mm, reducing expansion
  to 0.07 mm where needed
- 3D Body layer: body, leads, terminals and pads
- no board shape on a footprint

Where the datasheet is silent: annular ring at least 0.15 mm, paste ratio 1.0 (0.5 on a
thermal pad), roundrect radius 0.25 of the short axis.

The nightly's footprint editor makes the blank: File > New Footprint, which reports
`benri-projects:Untitled`. Write every item with `write_footprint_items` and `save: false`,
then `save_footprint_as` with `library="benri-projects"`. Saving the placeholder would create
an `Untitled` entry or raise the Save As dialog, so the tool refuses. The save writes a copy:
reopen with `open_library_item` before editing again, and confirm with `get_footprint_items`.

## Model

`kicad-libs/cad/<name>.part.js`, exported to
`kicad-libs/libs/benri-projects/benri-projects.3dshapes/<name>.step`.

Author it through the FluidCAD MCP against the running `cad` workspace, in millimetres,
centred on the footprint origin, Z up, `z = 0` at the board surface. Use one `part()` per
material so the colours survive the export. Sketch each block on its own offset plane:
`extrude()` fuses with anything it touches, so a later `translate()` drags the accumulated
body with it.

```sh
cd kicad-libs/cad
node node_modules/.bin/fluidcad export step -w . -e <name>.part.js -o 3dshapes/<name>.step
cp 3dshapes/<name>.step ../libs/benri-projects/benri-projects.3dshapes/
```

Take the outline and the feature positions from the package drawing, not the footprint. Check
it by drawing top, front and right and comparing against the snips:

```sh
for p in top front right; do
    node node_modules/.bin/fluidcad export svg -w . -e <name>.part.js --plane $p \
        -o /tmp/kicad/plot/$p.svg
    rsvg-convert -d 2400 -p 2400 /tmp/kicad/plot/$p.svg -o /tmp/kicad/plot/$p.png
done
```

Attach it with `write_footprint_models`, `lib_id="benri-projects:<name>"` and an absolute
`filename`. Do it after the last footprint save: a KiCad save rewrites the file from the
editor's copy and drops the model. `get_footprint_models` reads it back, and `missing_files`
names a path that does not exist.

## Parts DB

```sh
partslib part add --set pn=<pn> --set mfn=<manufacturer> --set mfn_pn=<pn> \
    --set description=<package and function> --set datasheet=<url> \
    --set schematic=benri-projects:<symbol> --set footprint=benri-projects:<footprint>
```

Use `part` for an IC, a connector or anything untyped, and `resistor`, `capacitor` or
`microcontroller` only for those catalogues. The catalogue validates both library ids, so add
them first. Check with `partslib kicad categories`, `partslib kicad parts 4` and
`partslib kicad part <pn>`.

## Check

Export both items as SVG with the nightly's `kicad-cli` in `just base shell`, rasterise at
300 dpi and look:

```sh
just base shell /install/bin/kicad-cli sym export svg \
    /opt/kicad/libs/benri-projects/benri-projects.kicad_sym \
    --symbol <symbol> --output /tmp/kicad/plot/<pn>
just base shell /install/bin/kicad-cli fp export svg \
    /opt/kicad/libs/benri-projects/benri-projects.pretty \
    --fp <footprint> --output /tmp/kicad/plot/<pn>
rsvg-convert -d 300 -p 300 "/tmp/kicad/plot/<pn>/<name>.svg" -o ".work/$pn/plot/<name>.png"
```

No two graphics on one layer may overlap, and no text may sit on a line, a pad or another
text. Reading the item back as data does not show this. Delete the plots when clean; `.work/`
is scratch.

## Rules

- The fitted variant only; say which package the outputs describe.
- Copy the printed number and unit exactly, and cite the PDF page on every snip.
- If the datasheet does not state a value, write `Not stated in the datasheet.`; do not invent.
- Never the host KiCad, and never a text editor on `*.kicad_sym`, `*.kicad_mod` or `*.step`.
- The part folder holds `<pn>.pdf` and `figures/`; everything else goes under `.work/<pn>/`.
