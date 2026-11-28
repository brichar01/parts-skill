# Figure brief

The part folder keeps two kinds of image: the typical application circuit and the vendor's
recommended land pattern. A package drawing is allowed when it is the only place a footprint
dimension appears. Graphs, characteristic curves, block diagrams, timing diagrams and
marketing images are not kept.

Name every file `p<page>_<slug>`, in snake case, for example:

```text
figures/p1_application_circuit.svg
figures/p12_land_pattern.png
figures/p14_package_drawing.svg
```

The page number in the name is the PDF page the region was cropped from.

## Cropping

The GUI renders the page from the vector content and writes the crop in the same geometry, so
it is the preferred tool. Drag a box, then save it as SVG for vector artwork or PNG for a
scan:

```sh
cd parts-skill
uv run python tools/crop_gui.py "../parts/$pn" --page 12
```

The crop lands in `parts/<pn>/figures/`. Closing the window returns to the loader, which
lists the datasheets under `parts/`.

Headless fallback, with the box in pixels of the 100 dpi page render and the output at
200 dpi:

```sh
python3 -I parts-skill/tools/crop_figure.py "parts/$pn/$pn.pdf" 12 100 200 500 700 \
    "parts/$pn/figures/p12_land_pattern.png"
```

Find the box of an embedded raster image, in points, with:

```sh
python3 -I parts-skill/tools/image_boxes.py "parts/$pn/$pn.pdf" --page 12
```

A point converts to 100 dpi render pixels as `point * 100 / 72`.

## What each crop has to show

**Application circuit.** The whole circuit the datasheet labels as typical or recommended,
including every external component and its value or value range. Do not crop away the caption
or the notes under it when they carry values. One crop per distinct circuit, so a part with a
separate shutdown or protection circuit keeps that circuit too.

**Land pattern.** The recommended land pattern drawing only, with its pad dimensions, pitch
and any thermal pad detail. This crop is the footprint's evidence, so it must show every
number the footprint uses. If the vendor prints the land pattern inside a package drawing,
crop a box that includes both.

**Package drawing.** Only when a body dimension the footprint needs is printed nowhere else.
Crop the drawing and the dimension table together, so the values are visible next to the
picture.

## Check before you finish

1. Every figure is one of the three kinds above. Delete any crop that is not.
2. Every name is `p<page>_<slug>` and the page exists.
3. Every file opens.
4. The application circuit crop shows the components and their values.
5. The land pattern crop shows every dimension the footprint uses.
