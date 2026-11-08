---
name: parts-skill
description: >
  Turn a component datasheet PDF into a reviewable part folder: a clean
  page-by-page text extraction, an annotated figure manifest and crops, a
  compact engineering summary with electrical characteristics, register maps
  and a review checklist, and a footprint YAML source. Use when asked to
  extract, clean, summarise, or characterise a component datasheet, or to
  produce a KiCad footprint source from a PDF.
---

# Datasheet extraction

This skill is the routine for one datasheet PDF. It produces one part folder with four
reviewable artifacts. The PDF is the source of truth. Every value in every artifact must be
traceable to a page.

All paths below are relative to this skill directory. Replace `<C>` with the part code, the
folder name such as `MCP2221AT-I_ST`.

## Review gates

The work is gated, one stage at a time. A stage is never started until the user has approved
the previous gate.

At every gate:

1. Present the artifact or evidence listed under that gate.
2. State the open questions, assumptions and anything you could not verify.
3. Stop. Do not run the next stage, do not make speculative fixes, and do not start a later
   artifact while waiting.
4. Wait for explicit approval. "Looks good", "approved" or "continue" moves to the next
   stage. A request for changes returns to the current stage.
5. After a change, present the affected gate again. Do not advance on an earlier approval.

A general instruction to "extract this PDF" is approval to start at Gate 0 only. It is not
approval to run through the whole workflow. The first reply is the Gate 0 review.

## Output contract

| File | What it is |
|---|---|
| `parts/<C>/<C>.pdf` | The datasheet. The file name must match the folder name, because every tool assumes `<C>.pdf`. |
| `parts/<C>/text_extraction.md` | Index of chapter files for a long document, or the clean full extraction for a short one. |
| `parts/<C>/text/` | Chapter files split from the extraction. Each keeps the original `## Page N` headings. |
| `parts/<C>/chapters.tsv` | Chapter map used by `tools/split_chapters.py`: file, start page, end page and title. |
| `parts/<C>/figures/` | Kept figure crops, and `figures.tsv`, the manifest with file, page, reference, name and caption. |
| `parts/<C>/summary.md` | Overview, electrical characteristics, communications and register map (one line when there is no bus), review checklist. |
| `parts/<C>/footprint.yaml` | Footprint source in the grammar at `references/footprint-grammar.md`. |
| `parts/<C>/extraction_report.md` | Optional. Known datasheet defects and unresolved extraction issues, each cited. |

Scratch files (renders, raw `pdfimages` output, backups) live under `.work/<C>/` and are not
part of the output.

## Before you start

1. Parse the orderable part number. The datasheet may cover several voltages, packages or
   channel counts. Record the fitted variant. The summary and the footprint describe that
   variant only.
2. Locate the PDF and read enough of page 1 and the ordering information to identify the
   datasheet title, manufacturer, document number, revision, package family and pin count.
   Do not extract or create the part folder yet.

### Gate 0 — confirm the part and variant

Before creating the folder or extracting anything, present:

- the requested part code and PDF path
- the proposed folder name
- the datasheet title, manufacturer, document number and revision
- the orderable part number and the fitted variant and package you propose to cover
- the package family and pin count, when the datasheet states them
- any mismatch between the requested part, the folder name, the PDF and the orderable number

Ask the user to confirm the part and the fitted variant. Stop. Do not create the folder or the
extraction until the user approves. If the user corrects the part or variant, update the plan
and present Gate 0 again.

After Gate 0 is approved, create the folder and copy the PDF:

```sh
C=<PART>
mkdir -p "parts/$C"
cp "/path/to/$C.pdf" "parts/$C/$C.pdf"
```

If the PDF has another name, rename it to `<C>.pdf`. Then read the reference for the step before
doing it. Do not work from this summary alone.

## Workflow

### 1. Raw extraction

```sh
C=<PART>
uv run python tools/extract_datasheets.py parts .work --parts "$C"
```

This writes `parts/<C>/text_extraction.md` with `pdftotext -layout` output, and puts page
renders and raw images under `.work/<C>/`. The stdlib tools also run with
`python3 -I tools/extract_datasheets.py ...`; use `uv run` when the GUI is involved.

If the PDF is already extracted and you need to start over, add `--force`. Use
`--renders-only` to refresh renders without touching a cleaned extraction.

#### Gate 1 — confirm the raw extraction

Present the page count, the number of `## Page N` headings, the raw image count, a short
sample of page 1, and any tool warning or failure. Ask the user to confirm the source is the
right document and that cleaning may start. Stop.

### 2. Clean the text extraction

Read `references/text-extraction.md`. Back the extraction up under `.work/<C>/` first.

For a long document, split the extraction by chapter before cleaning it. Author
`parts/<C>/chapters.tsv` from the datasheet's table of contents, using top-level chapters. A
chapter that starts mid-page stays with the chapter it follows, so pages are never split in
two. Then run:

```sh
python3 -I tools/split_chapters.py "parts/$C/text_extraction.md" \
    "parts/$C/chapters.tsv" --replace
```

This writes `parts/<C>/text/*.md` and replaces `text_extraction.md` with an index. Each chapter
file keeps the original `## Page N` headings. Run the conservative cleaner, then clean the
chapter files in place, one chapter at a time:

```sh
python3 -I tools/clean_extraction.py "parts/$C/text/"*.md
python3 -I tools/expand_lists.py "parts/$C/text/"*.md
python3 -I tools/join_list_continuations.py "parts/$C/text/"*.md
```

For a short document, edit `text_extraction.md` in place instead and run the same passes on it.

Keep the page headings and page order. Restore tables, headings, columns, symbols and equations.
Never summarise, reword, or replace text with an image link. If a real datasheet defect or
unresolved glyph remains, record it in `parts/<C>/extraction_report.md` under `## Known issues`,
with the page citation.

#### Gate 2 — review the cleaned extraction

Present the chapter list with page ranges and line counts, the page coverage, the tables and
equations restored, any tables left fenced, any known issues, and the diff size. Name the files
to review. Ask the user to approve the text before figures begin. Stop.

### 3. Extract and annotate the figures

Read `references/figures.md`. Find the important figures and images, keep them as vector
crops (`.svg`) where possible or raster crops (`.png`) otherwise, and write
`parts/<C>/figures/figures.tsv` from `assets/figures.tsv`.

Useful commands:

```sh
PDF="parts/$C/$C.pdf"

# Embedded raster images and their page positions, in points.
python3 -I tools/image_boxes.py "$PDF" --page 12-13

# Inspect a vector page, or write the page SVG for close reading.
python3 -I tools/pdf_vector_paths.py "$PDF" 12 --stroked --min-points 3
python3 -I tools/pdf_vector_paths.py "$PDF" 12 --svg-out /tmp/page12.svg

# Find graph frames and curves; --write emits SVG crops and calibrated CSV.
python3 -I tools/vector_graphs.py "parts/$C" --page 12
python3 -I tools/vector_graphs.py "parts/$C" --page 10-13 --write

# Interactive crop: page points, SVG or PNG, writes into parts/<C>/figures/.
uv run python tools/crop_gui.py "parts/$C" --page 12

# Headless PNG crop: the box is in pixels of the 100 dpi render.
python3 -I tools/crop_figure.py "$PDF" 12 100 200 500 700 "parts/$C/figures/p12_crop.png"
```

For a raster image listed by `image_boxes.py` in points, the `crop_figure.py` box in 100 dpi
pixels is `point * 100 / 72`.

#### Gate 3 — review the figure set

Present the manifest as a readable list or table, counts by origin, the captioned figures
that are missing or deliberately absent, and the crops the user should inspect. Ask the user
to approve the figure set and annotations before the summary begins. Stop.

### 4. Write the summary

Read `references/summary.md`. Copy `assets/summary.md` to `parts/<C>/summary.md` and fill it.
The required sections are Overview, Electrical characteristics, Communications interface and
register map (one line when there is no bus), and Review checklist.

#### Gate 4 — review the summary

Present each section, the citation count, every unresolved `Not stated in the datasheet.`
item, and the full review checklist. Name the file to review. Ask the user to approve the
summary before the footprint begins. Stop.

### 5. Write the footprint YAML

Read `references/footprint.md`, then the full grammar at
`references/footprint-grammar.md`. Copy `assets/footprint.yaml` to
`parts/<C>/footprint.yaml` and characterise the fitted package. Use the house constants in
`house/footprint-rules.yaml`. Do not emit a `.kicad_mod`; the generator and validator live in
`kicad-minimal-mcp`.

#### Gate 5 — review the footprint

Present the package family and generator, the land mode, the number of dimensions observed
and excepted, every exception and deviation, and the cross-check against the summary's
package, pin count and land-pattern page. Ask the user to approve the footprint before the
final checks. Stop.

### 6. Check the result

- Count pages. `pdfinfo "parts/$C/$C.pdf"` reports `Pages:`. The extraction or its chapter
  files must hold exactly that many `## Page N` headings, numbered 1 to N, and
  `chapters.tsv` must cover every page exactly once.
- Check the figure manifest. Every row names an existing file. Every kept SVG or PNG has a
  row. Every package drawing, pinout, block diagram, graph and application circuit is either
  kept or deliberately absent with a reason.
- Check the summary. Every row and bullet has a citation. Every cited page exists. Every value
  appears on the page it cites, or is written as `Not stated in the datasheet.`
- Check the footprint against the summary. Package, pin count, land-pattern page and fitted
  variant agree. Every dimension has a source, and either an `observe` expression or an
  `exception`.
- Read the review checklist by eye. It is the section a later reviewer relies on.
- Run the tool tests after changing a tool:

  ```sh
  uv run pytest
  ```

#### Gate 6 — final acceptance

Present the check results, the residual warnings, and any item that still needs a human
decision. Ask the user to accept the part or return to a named stage. Stop. Do not mark the
part complete until the user accepts.

## Hard rules

- **Stop at every gate.** The workflow is not a batch job. One stage, one review, one approval.
- **Page N is PDF page N.** Never renumber, merge or move pages. Every citation and every
  summary link depends on this.
- **Never split a page across chapter files.** A chapter that starts mid-page stays with the
  chapter it follows. The index and `chapters.tsv` cover every page exactly once.
- **Cite every value.** Use the datasheet's own section, table, figure or equation number in
  the label, for example `([Table 4-1, p. 3](<C>.pdf#page=3))`.
- **Do not invent.** If a reviewer needs a value the datasheet does not state, write
  `Not stated in the datasheet.` If you derive a value, show the derivation in the same cell.
- **The fitted variant only.** State which variant the summary and footprint describe.
- **No board context.** Name no board, designator, net or application. State each requirement
  in the datasheet's terms.
- **Copy values exactly.** Keep the printed number and unit. Use `µ`, `Ω`, `°C`, `±` and a
  space between number and unit. Do not round.
- **Keep the part folder clean.** Raw images, renders and backups go under `.work/`.

## Reference map

| Read | When |
|---|---|
| `references/text-extraction.md` | Before cleaning `text_extraction.md` |
| `references/figures.md` | Before cropping or writing `figures.tsv` |
| `references/summary.md` | Before writing `summary.md` |
| `references/footprint.md` | Before writing `footprint.yaml` |
| `references/footprint-grammar.md` | Before authoring or checking a footprint |
| `house/footprint-rules.yaml` | Before resolving a `const.*` value |
| `assets/summary.md` | As the summary skeleton |
| `assets/figures.tsv` | As the manifest header |
| `assets/footprint.yaml` | As the footprint skeleton |
