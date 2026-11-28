# Library brief

Three things get created from one datasheet: a symbol, a footprint, and a catalogue entry
that points at both. The house rules are `house-rules/Symbols.md` and
`house-rules/Footprints.md`. Read them first. This page only says how to apply them with
the tools at hand.

Both library items live in `kicad-libs/libs/benri-projects/`:

```text
benri-projects.kicad_sym                  symbol library, one entry per part
benri-projects.pretty/<name>.kicad_mod    one file per footprint
```

Work against the workspace nightly KiCad (`just base kicad`), never the host KiCad. The IPC
tools cannot create a blank library item or register a library, so the blank item and the
name are made by hand in KiCad's library editors. Everything inside the item is then written
through the MCP tools.

## Symbol

1. **Name it.** `[ManufacturerCode]-[BasePartNumber][_Variant]`, for example `TI-TPS55287`.
   The code is a 4 to 7 character manufacturer abbreviation, and the base part number drops
   order-only suffixes such as reel or tray codes.
2. **Create it blank.** In the KiCad symbol editor, create the symbol in `benri-projects`
   under that name and save.
3. **Set the fields by hand.** The IPC API refuses field create and update, so Reference,
   Value, Footprint, Datasheet, Description, Keywords and any manufacturer fields are typed
   into the symbol editor. `Value` is the orderable part number. `Footprint` defaults to
   `benri-projects:<footprint name>`. `Datasheet` is the URL, not the local PDF.
4. **Draw with the tool.** Build pins and graphics with `write_symbol_items`, in the shape
   `get_symbol_items` returns. Pins carry the name, the number, the electrical type and the
   graphic style from the pin table. Put the body in one rectangle, power and ground on the
   sides the house symbols use, and the pin names inside.
5. **Read it back.** Saving regenerates every child item UUID, so re-read the symbol before
   the next edit and confirm the pin count, the pin numbers and the body.

Fill the pin table from the datasheet, not from the footprint. Alternate functions go in the
pin name or as alternate pin modes.

## Footprint

1. **Pick the land pattern.** Use the vendor's recommended land pattern, cited to its page.
   Only when the datasheet prints none, build an IPC land pattern and say so. Pad designators
   are numbers.
2. **Name it.** Generic parts follow IPC-7351B,
   `PACKAGEFAMILY_[pitch]P[body]X[length]X[height]_[pins][density]`, for example
   `QFN_50P500X400X80_29ST355X255`. Manufacturer-specific parts follow
   `[ManufacturerCode]-[MFRPackageCode][-Variation]_[Density]`, for example
   `TI-DBV0006A_R`.
3. **Create it blank.** In the KiCad footprint editor, create the footprint in
   `benri-projects` under that name and save.
4. **Draw with the tool.** Build pads and graphics with `write_footprint_items`, in the shape
   `get_footprint_items` returns. The numbers come from the land pattern crop in
   `parts/<pn>/figures/`.
5. **Apply the house layers.** The courtyard is the body and pads plus 0.25 mm, with a
   0.05 mm line. The silk outline follows the maximum body dimensions at 0.2 mm and clears
   the pads. The assembly outline excludes lead protrusions and uses 0.1 mm. Add the 1 mm
   centre cross at 0.1 mm and the pin 1 marker. Solder mask expansion is the rule value, not
   zero. Orientation is IPC-7351.
6. **Description.** Start with the package type and pin count, then the manufacturer package
   code and the land pattern source.
7. **Read it back.** Confirm the pad count, the pad sizes and the pitch against the crop.

Settings that are per-library rather than per-footprint stay as they are.

## Plot them and read them back

Both items are checked as pictures before they go in the catalogue. Overlapping text is the
usual defect: a field over a pin number, a pin name over the body edge, a designator over a
pad. Reading the item back as data does not show it.

The KiCad MCP edits the open library item but does not plot one, so export the SVG with the
nightly's `kicad-cli` in the same dev shell. The container sees the libraries under
`/opt/kicad/libs/benri-projects` and the host's `/tmp/kicad` under `/tmp/kicad`, so the plots
survive the container:

```sh
just base shell /install/bin/kicad-cli sym export svg \
    /opt/kicad/libs/benri-projects/benri-projects.kicad_sym \
    --symbol <symbol name> --output /tmp/kicad/plot/<pn>

just base shell /install/bin/kicad-cli fp export svg \
    /opt/kicad/libs/benri-projects/benri-projects.pretty \
    --fp <footprint name> --output /tmp/kicad/plot/<pn>
```

Rasterise each SVG and open the PNG:

```sh
mkdir -p ".work/$pn/plot"
rsvg-convert -d 300 -p 300 "/tmp/kicad/plot/$pn/<name>.svg" \
    -o ".work/$pn/plot/<name>.png"
```

Look at the picture. Two graphics on the same layer may not overlap, and text may not sit on
top of a line, a pad or another text:

- Symbol: the Reference, Value and Description fields clear the body and each other. Pin
  names stand inside the body without crossing the outline, and pin numbers sit outside it
  without touching the pin line or a neighbouring number. A text that is wider than its pin
  pitch is a defect even when nothing overlaps.
- Footprint: silk clears the pads, the mask openings and the courtyard. The Reference and
  Value sit on the assembly layer beside the body, not over a pad and not over each other.
  The pin 1 marker clears the pads and the pin numbers. The centre cross stays inside the
  body and clear of any field. Silk does not cross silk.
- Both: every layer that carries more than one graphic has no two of them overlapping. Fix
  the item through the MCP, save, plot again, and look again.

Delete the plots when the check passes. `.work/` is scratch.

## Catalogue entry

The catalogue validates `schematic` and `footprint` against the two libraries, so add both
library items first.

```sh
partslib part add --set pn=<pn> --set mfn=<manufacturer> --set mfn_pn=<pn> \
    --set description=<package and function> --set datasheet=<url> \
    --set schematic=benri-projects:<symbol name> \
    --set footprint=benri-projects:<footprint name>
```

`part` holds the fields every catalogue entry shares. Use `part` for an IC, a connector or
anything else without a typed catalogue, and `resistor`, `capacitor` or
`microcontroller` only when the part belongs to one of those. `part filter '{"type":"part"}`
lists the untyped entries, which is what category 4 of the KiCad library serves.

Check the result the way KiCad sees it:

```sh
partslib kicad categories
partslib kicad parts 4
partslib kicad part <pn>
```
