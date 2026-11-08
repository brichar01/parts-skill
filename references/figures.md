# Figures and images

The output is `parts/<C>/figures/`, holding the kept crops and `figures.tsv`. The manifest is
the annotation: it records what each file is, which datasheet figure it comes from, and which
page it belongs to. A reviewer should be able to open the folder and find the block diagram,
the pinout, the package drawing, the land pattern and the graphs without searching the PDF.

## What to keep

Keep the figures a designer or reviewer needs:

- functional block diagram
- pinout and pin configuration
- package drawing and package dimensions
- recommended land pattern and stencil
- typical application circuit
- graphs with axis labels: efficiency, dropout, output voltage, timing, thermal derating
- timing diagrams
- any captioned figure the summary or footprint cites

Delete logos, soft masks, all-black or all-white silhouettes, tiny decorative icons,
one-pixel strips, and duplicate fragments. Do not keep an image merely because `pdfimages`
produced it.

## Naming

Use the page and the datasheet reference, then a short slug:

```text
p<page>_<reference-slug>_<name>.<ext>
```

Examples:

```text
p4_fig3-1_functional-block-diagram.svg
p7_fig2-7_dropout-vs-output-current.svg
p7_fig2-7_dropout-vs-output-current_curves.csv
p2_pinout_sot-23.svg
p9_table5-2_register-map.png
```

- `<page>` is the PDF page number, not the printed page number.
- `<reference-slug>` is the datasheet's own number, lower-case, with `fig` or `table`:
  `fig3-1`, `table5-2`. Use `pinout`, `package` or `land` when the drawing has no number.
- `<name>` is three to six lower-case hyphenated words.
- Use `.svg` for vector art and `.png` for raster art. A graph may have a companion
  `<same-stem>_curves.csv` of calibrated axis values.
- The `file` cell in `figures.tsv` is relative to `figures/`.

## Manifest

`parts/<C>/figures/figures.tsv` is tab-separated. Start from `assets/figures.tsv`:

```text
file	page	reference	name	caption	origin
```

| Column | Meaning |
|---|---|
| `file` | File name inside `figures/` |
| `page` | PDF page number, 1-based |
| `reference` | Datasheet figure, table or drawing reference, such as `Figure 3-1`, `Table 5-2`, `Pin configuration`. Use `-` when the source has no reference. |
| `name` | Short human name, matching the file slug |
| `caption` | Caption as printed, or a short description when the drawing has no caption |
| `origin` | `pdfimages`, `crop`, `vector`, or `manual` |

Rules:

- One row per kept file. Do not list a `_curves.csv` separately; it belongs to its SVG row.
- Every row names a file that exists. Every kept `.svg` or `.png` in `figures/` has a row.
- The `page` must exist in the PDF.
- Do not rename a file without updating its row.
- The manifest is the index `vector_graphs.py` reads to name new crops, so create the rows
  before the writing pass when you can.

## Finding figures

### Embedded raster images

`image_boxes.py` reports where `pdfimages`-style images are placed on the page. Coordinates
are page points:

```sh
python3 -I tools/image_boxes.py "parts/$C/$C.pdf"
python3 -I tools/image_boxes.py "parts/$C/$C.pdf" --page 12-13
python3 -I tools/image_boxes_csv.py "parts/$C/$C.pdf" > ".work/$C/images.csv"
```

Raw images from `extract_datasheets.py` are in `.work/<C>/images/`. They are extraction
scratch. Rename and move a kept image into `figures/`; delete the rest. `pdfimages` does not
recover a vector drawing.

### Vector figures

A vector PDF stores line art as paths. Inspect a page before cropping:

```sh
python3 -I tools/pdf_vector_paths.py "parts/$C/$C.pdf" 12 --stroked --min-points 3
python3 -I tools/pdf_vector_paths.py "parts/$C/$C.pdf" 12 --svg-out /tmp/page12.svg
```

`--stroked` drops filled text and logos. `--min-points` hides gridlines and legend samples.
Use the page SVG to read small labels, and the page render to see what a reader sees.

For graphs, let `vector_graphs.py` find the frame, fit the tick labels and write the crop and
curve CSV:

```sh
python3 -I tools/vector_graphs.py "parts/$C" --page 12
python3 -I tools/vector_graphs.py "parts/$C" --page 10-13 --write
```

Without `--write` it only reports frames, curve counts, tick fits and captions. With
`--write` it writes into `parts/<C>/figures/` by default. If a manifest row matches the page
and reference, the crop reuses that row's file stem. Otherwise it writes
`p<page>_fig<number>.svg`. Rename and add the row if the default name is not the one you
want.

Limits: a raster figure has no vector paths. A boxed schematic has no numeric tick labels and
is skipped. A graph with non-numeric ticks gets an SVG crop and no CSV. A curve drawn as a
filled shape is not found; keep the page SVG instead.

### Manual crops

The interactive crop tool shows the page at page-point coordinates and writes SVG or PNG:

```sh
uv run python tools/crop_gui.py "parts/$C" --page 12
```

Drag a box, save into `parts/<C>/figures/`, then rename to the convention above. The default
name is `p<page>_crop.svg`; it is only a suggestion.

Use `crop_figure.py` when you already know the box and want a headless PNG:

```sh
python3 -I tools/crop_figure.py "parts/$C/$C.pdf" 12 <left> <top> <right> <bottom> \
    "parts/$C/figures/p12_pinout.png"
```

The box is in pixels of the 100 dpi render, so convert page points with
`pixel = point * 100 / 72`.

For a headless vector crop, use page points directly:

```sh
uv run python tools/crop_svg.py "parts/$C/$C.pdf" 12 100 200 300 400 \
    "parts/$C/figures/p12_pinout.svg"
```

The suffix chooses SVG or PNG. The points match `pdf_vector_paths.py` output.

## Check before you finish

1. Open every package drawing, land pattern and pinout crop. Confirm the box holds the whole
   drawing, the labels are readable, and no neighbouring figure is included.
2. Open at least every fifth other crop. Check the caption and the page against the PDF.
3. Verify the manifest against the folder:

   ```sh
   # Every file named in the manifest exists.
   cut -f1 "parts/$C/figures/figures.tsv" | tail -n +2 | while read -r f; do
       test -e "parts/$C/figures/$f" || echo "missing: $f"
   done
   ```

4. Confirm the package drawing, pinout, block diagram, graphs and application circuit are in
   the manifest. A drawing the datasheet captions but the folder does not hold is a gap.

## Review gate

Finish this stage by presenting Gate 3 in `SKILL.md`: the manifest, counts by origin, missing or
deliberately absent figures, and the crops to inspect. Stop. Do not begin the summary until the
user approves the figure set.
