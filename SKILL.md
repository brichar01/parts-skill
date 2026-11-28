---
name: parts-skill
description: >
  Add one part to the house libraries from its datasheet. Produces a part
  folder holding the datasheet, a short summary of its usage, absolute maximum
  ratings and pin descriptions, and image crops of the application circuits and
  the recommended land pattern; adds the symbol and footprint to the
  benri-projects KiCad libraries in the house style; and registers the part in
  the kicad-partslib catalogue. Use when asked to add or document a part, or
  after identifying a part with another tool.
---

# Add a part from its datasheet

One datasheet, one part folder, one symbol, one footprint, one catalogue entry. The
datasheet is the only source.

Paths are relative to the workspace root, `/home/benri/workspaces/kicad-mcp`. This skill is
the `parts-skill/` folder inside it. Replace `<pn>` with the orderable part number, which is
also the folder name, for example `TPS55287RYQR`.

## Output

| Path | What it is |
|---|---|
| `parts/<pn>/<pn>.pdf` | The datasheet, named after the part number. |
| `parts/<pn>/summary.md` | Usage, absolute maximum ratings and pin descriptions, every value cited to a page. |
| `parts/<pn>/figures/` | The application circuit and land pattern crops, named for the page they come from. |
| `kicad-libs/libs/benri-projects/benri-projects.kicad_sym` | The symbol. |
| `kicad-libs/libs/benri-projects/benri-projects.pretty/<name>.kicad_mod` | The footprint. |
| kicad-partslib catalogue | The part entry, pointing at both library ids. |

Those three entries are the whole part folder. Text dumps, page renders, reference layout
files and backups live under `.work/<pn>/`.

## Two reviews, nothing in between

There are exactly two stops: step 1, before any work, and step 7, at the end. Steps 2 to 6
run without asking. Do not present intermediate artifacts for approval.

At each stop, present what the step asks for, state the open questions and anything you
could not verify, then stop and wait. A correction returns to the failing step, not to the
start.

## 1. Select the part and get the documents (review)

1. Parse the orderable part number. A family datasheet covers several voltages, packages or
   channel counts. Decide which fitted variant this part is, with its package and pin count.
2. Download the datasheet PDF from the manufacturer. Download the vendor layout guide, land
   pattern or reference footprint file when the vendor publishes one. Keep the downloads in
   `~/Downloads` until the gate passes.
3. Check the download is the right document: the title, document number and revision on
   page 1 must cover the fitted variant, and the pin count must match the ordering code.

Present:

- the requested part number, the proposed folder name and the PDF path
- the datasheet title, manufacturer, document number, revision and page count
- the fitted variant and package you propose to cover, and the pin count
- the supplementary files downloaded, if any
- any mismatch between the request, the folder name, the PDF and the orderable number

Stop. Do not create the folder, extract, or crop anything yet. A general instruction to
"add this part" or "extract this PDF" approves step 1 only.

After approval:

```sh
pn=<PN>
mkdir -p "parts/$pn" ".work/$pn"
cp "~/Downloads/<downloaded>.pdf" "parts/$pn/$pn.pdf"
```

Move any vendor layout file or reference footprint into `.work/<pn>/`.

## 2. Read the datasheet

```sh
python3 -I parts-skill/tools/extract_datasheets.py parts .work --parts "$pn"
```

This writes `pdftotext -layout` output to `.work/<pn>/text_extraction.md` and 100 dpi page
renders to `.work/<pn>/page-*.png`. Nothing lands in the part folder. Pass `--force` to
refresh, or `--renders-only` to refresh the renders alone.

Read, in this order: the ordering information, the absolute maximum ratings, the pin
configuration and pin functions, the typical application circuit, and the package and land
pattern drawings. Copy values from these pages and nowhere else.

## 3. Crop the application circuits and land patterns

Read `references/figures.md`. Crop in the GUI, which writes into `parts/<pn>/figures/`:

```sh
cd parts-skill
uv run python tools/crop_gui.py "../parts/$pn" --page 12
```

Or headless, with the box in pixels of the 100 dpi render:

```sh
python3 -I parts-skill/tools/crop_figure.py "parts/$pn/$pn.pdf" 12 100 200 500 700 \
    "parts/$pn/figures/p12_land_pattern.png"
```

Keep two kinds of image, and only these:

- the typical application circuit, including the external components and their values
- the vendor's recommended land pattern

A package drawing is kept only when it is the only place a footprint dimension appears.
Graphs, characteristics curves, block diagrams, timing diagrams and marketing images are
not kept.

## 4. Write the summary

Read `references/summary.md`, copy `assets/summary.md` to `parts/<pn>/summary.md` and fill
it. The three sections are Usage, Absolute maximum ratings and Pins. Every value, bullet and
table row carries a citation to a PDF page, and every pin in the package has a row.

## 5. Add the symbol and the footprint

Read `references/library.md`, then `house-rules/Symbols.md` and
`house-rules/Footprints.md`. Work against the workspace nightly KiCad (`just base kicad`),
never the host KiCad. The IPC tools cannot create a blank library item, so create the empty
symbol and the empty footprint in KiCad's library editors first, saving them into
`benri-projects`, then build them with `write_symbol_items` and `write_footprint_items` and
confirm each save by reading it back with `get_symbol_items` and `get_footprint_items`.

The footprint uses the vendor's recommended land pattern. The house courtyard, silk and
assembly values are in `house/footprint-rules.yaml`.

Before moving on, export both items as SVG with the nightly's `kicad-cli`, rasterise them and
read the pictures back. Nothing on one layer may overlap anything else on that layer: no
field over a pin number, no pin name across the body, no designator over a pad. The
commands and the checklist are in `references/library.md`.

## 6. Add the part to the catalogue

```sh
partslib part add --set pn=<pn> --set mfn=<manufacturer> --set mfn_pn=<pn> \
    --set description=<plain description> --set datasheet=<url> \
    --set schematic=benri-projects:<symbol name> \
    --set footprint=benri-projects:<footprint name>
```

`part add` is right for an IC, a connector or anything without a typed library. Use
`partslib resistor|capacitor|microcontroller add` only when the part belongs to one of those
catalogues. The catalogue validates `schematic` and `footprint` against the libraries, so
add the library items first.

## 7. Verify the result (review)

Run each check and present the output.

1. The documents. `pdfinfo "parts/$pn/$pn.pdf"` reports the page count you presented in
   step 1. `ls "parts/$pn"` holds exactly `<pn>.pdf`, `summary.md` and `figures/`.
2. The figures. Every file in `figures/` is an application circuit, a land pattern or a
   package drawing that a footprint dimension depends on. Each opens, and its name says
   which page it came from. Nothing is a graph or a block diagram.
3. The summary. It has the three sections. Every citation points at an existing page. Every
   absolute maximum in the datasheet appears, and every pin number appears once. Read the
   absolute maximum table and the pin table on the render and confirm the values by eye.
4. The symbol. The plot from `references/library.md` reads clean at 300 dpi: no field, pin
   name or pin number overlaps another graphic on its layer. `partslib kicad part <pn>`
   returns the symbol id, and the symbol carries a body and every pin. The name and fields
   follow `Symbols.md`.
5. The footprint. Its plot reads clean the same way: silk clears the pads and the courtyard,
   the fields clear each other and the pads, and the pin 1 marker clears the pin numbers.
   The name follows `Footprints.md`, the pads match the recommended land pattern, and the
   courtyard is 0.25 mm beyond the body and pads. Compare it against the land pattern crop.
6. The catalogue. `partslib kicad categories` lists the part under `Parts`, and
   `partslib kicad parts 4` carries `symbolIdStr`. Open it in the Symbol Chooser of the
   nightly and confirm the symbol resolves with its body and pins.
7. The working tree. `git -C kicad-libs status --short` shows the new footprint file and the
   changed symbol library, and nothing else.

Present the checks, the residual warnings, and anything a human still has to decide. Ask
the user to accept the part or return to a named step. Stop.

## Hard rules

- **Two stops only.** Step 1 and step 7. Do not present intermediate work for approval.
- **Page N is PDF page N.** Never renumber, merge or move pages. Every citation depends on
  it.
- **Cite every value.** Use the datasheet's own table, figure or section number in the
  label, for example `([Table 6-1, p. 9](<pn>.pdf#page=9))`.
- **Do not invent.** If the datasheet does not state a value, write
  `Not stated in the datasheet.` If you derive a value, show the derivation in the same
  cell.
- **The fitted variant only.** State which variant the summary and footprint describe.
- **No board context.** Name no board, designator, net or application. State each
  requirement in the datasheet's terms.
- **Copy values exactly.** Keep the printed number and unit. Use `µ`, `Ω`, `°C`, `±` and a
  space between number and unit. Do not round.
- **Keep the part folder to three entries.** Everything else goes under `.work/<pn>/`.
- **Use the workspace nightly.** Never the host KiCad, for authoring or for verification.

## Reference map

| Read | When |
|---|---|
| `references/summary.md` | Before writing `summary.md` |
| `references/figures.md` | Before cropping or naming a figure |
| `references/library.md` | Before creating the symbol and the footprint |
| `assets/summary.md` | As the summary skeleton |
| `house/footprint-rules.yaml` | Before setting a footprint distance |
| `house-rules/Symbols.md` | Before naming or filling in the symbol |
| `house-rules/Footprints.md` | Before naming or drawing the footprint |
