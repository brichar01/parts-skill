# parts-mcp

Datasheet collection for the parts MCP.

```text
parts/<CHIPCODE>/
    <CHIPCODE>.pdf
    text_extraction.md
    summary.md
    footprint.yaml          proposed footprint source, see mcp/footprint-grammar.md
    figures/
tools/          extraction tools and the interactive crop tool
tests/          geometry and rendering tests
extraction/     text and table extraction work
mcp/            MCP server and the footprint grammar
house/          house footprint rules merged with the personal hardware guidelines
```

`text_extraction.md` and `summary.md` are empty placeholders. The PDFs are the source of truth.
The vector graph tools work on this layout directly, with the standard library and the Poppler
command-line tools only:

```sh
python3 -I tools/pdf_vector_paths.py parts/THVD1450D/THVD1450D.pdf 12 --stroked --min-points 3
python3 -I tools/vector_graphs.py parts/THVD1450D --page 12
python3 -I tools/vector_graphs.py parts/THVD1450D --page 12 --write
```

`tools/RUNBOOK.md` carries the extraction procedure from the original collection. Sections
written before the move still name the old `<CHIPCODE>/...` layout. The vector section uses
`parts/<CHIPCODE>/...` and writes to `parts/<CHIPCODE>/figures/`.

## Interactive crop tool

`tools/crop_gui.py` shows one datasheet page and turns a drag selection into a crop file.
It renders the page SVG that `pdftocairo` writes through librsvg and cairo,
so the pixels on screen come from the same drawing commands the saved SVG will contain.

The tool needs `pycairo` and `PyGObject`, which the uv project supplies. GTK 3, librsvg and
Poppler stay system packages.

```sh
uv sync
uv run python tools/crop_gui.py parts/THVD1450D --page 12
uv run python tools/crop_gui.py
uv run pytest
```

Without a path, the tool opens a loader window: it lists the datasheets under `parts/` with a
search box, opens any other PDF through **Open…** (Ctrl+O) or by dropping it on the window, and
returns to the list when the crop window closes. A crop window opened from the loader also has
an **Open…** button to switch datasheets.

Controls: page navigation (Page Up/Down or the header arrows), fit, 1:1, zoom with Ctrl+scroll
or `+`/`-`, and a live read-out of the pointer position in page points. Drag on the page to
select a region; drag inside it to move it, drag a corner or edge handle to resize it, arrow
keys nudge by 1 pt (Shift for 10 pt), and Esc clears. The selection is stored in page points,
so it stays put while you zoom and scroll, and it snaps on release to the whole-point box
`crop_page_svg` will write.

Press Enter or click **Save…** to write the selection. The dialog opens in
`parts/<CHIPCODE>/figures`, suggests `p<page>_crop.svg`, and picks the format from the file
filter or suffix: an SVG crop is the vector output of `crop_page_svg`, and a PNG is that same
SVG rasterised through cairo at the resolution in the dialog (72–1200 dpi, remembered for the
session). The status bar reports the written path, the crop box in points and the pixel size.

The writer is `tools/crop_writer.py`; `tools/pdf_vector_paths.py` holds the shared crop
geometry, so an interactive crop and a `vector_graphs.py` crop are the same drawing commands.
