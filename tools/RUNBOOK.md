# Datasheet extraction runbook

How to add a part to the datasheet collection: extract its text and figures, clean them with Haiku, and check the result.

## Prerequisites

- Poppler tools on `PATH`: `pdftotext`, `pdfimages`, `pdftoppm`, `pdfinfo`, `pdffonts`.
- A word list, one word per line, such as `/usr/share/dict/words`. The decoder and the audit both take it as an argument.
- Python 3. The scripts use only the standard library.
- Claude Code with the `haiku` model available to subagents.

## Layout

Each part has one folder, named by its chip code:

```
<C>/
  <C>.pdf                      datasheet (input)
  <C>_summary.md               curated summary, written in step 8 from the extraction and figures
  <C>_textextraction.md        page-by-page text, cleaned
  <C>_extraction_report.md     what the clean-up fixed and left, and the known issues
  images/
    fig<N>_<slug>.png          numbered figures
    p<page>_<slug>.png         unnumbered figures
    figures.tsv                file, page, figure, caption, origin
```

Every `## Page N` heading in the extraction matches page N of the PDF. Summaries cite `<C>.pdf#page=N`, so the page numbers must never move.

## Tools

| File | Does |
|---|---|
| `extract_datasheets.py` | Writes the raw extraction, the raw `pdfimages` output and 100 dpi page renders. Skips parts already extracted unless given `--force`, which overwrites cleaned work. `--renders-only` writes the renders and never touches a part folder, and `--parts` limits the run to named chip codes. Renders are disposable. Regenerate them with `--renders-only` whenever a fix pass needs them. |
| `crop_figure.py` | Crops a box from a page at 200 dpi. The box is in pixels of the 100 dpi render. |
| `haiku_instructions.md` | The brief each Haiku agent follows. |
| `haiku_symbols.md` | The brief for a symbol-only fix on given pages. Use it on parts cleaned before the brief had a LaTeX step, or when the audit shows `garbled-pages`. |
| `haiku_equations.md` | The brief for rebuilding layout-text equations as `$$` blocks on given pages. Use it when the audit shows `equation-pages`. |
| `decode_shifted_labels.py` | Decodes text a font with no ToUnicode map left shifted by a fixed amount. Prints what it would change, and writes it with `--apply`. |
| `haiku_transcribe.md` | The brief for replacing text no shift can decode with what the page render shows. Use it when the audit shows `control-pages`. |
| `audit_extractions.py` | The check pass. Compares each cleaned extraction with fresh `pdftotext` output. |
| `summary_brief.md` | The brief for writing `<C>_summary.md` from the extraction and figures: fixed section skeleton, citation and unit conventions, and the table headers the index reads. |
| `check_summary.py` | Checks a summary against the brief: structure, citations inside the datasheet, table numbers present on the cited pages, and tables the index can read. |
| `pdf_vector_paths.py` | Lists the vector drawing paths on one PDF page from the SVG text `pdftocairo` writes. Expands `<use>` of reused figure groups and skips glyph outlines. Use it to inspect a graph, schematic, table rule or package drawing, or save the page SVG with `--svg-out`. |
| `image_boxes.py` | Lists where images sit on each PDF page: page, index, left, top, width and height in points. Page ranges are selectable. `image_boxes_csv.py` is the thin wrapper that prints the same rows as CSV on stdout; both use `pdftohtml -xml` and do not extract the images. |
| `vector_graphs.py` | Finds plot frames on graph pages, writes vector `<figure>.svg` crops beside the PNGs, and fits the tick labels to the curve paths to write `<figure>_curves.csv` with one row per plotted point. Handles linear and log axes. Dry run without `--write`. |
| `crop_gui.py` | Interactive crop tool. Without a path it opens a loader that lists the PDFs under `parts/`, searches them, opens any other PDF, and returns to the list when the crop window closes. The crop window shows a page rendered from its SVG through librsvg and cairo, with page navigation, fit, 1:1, Ctrl+scroll zoom and a pointer read-out in page points. Drag selects a region, with move, resize handles, arrow-key nudging and Esc to clear; the selection snaps to the box `crop_page_svg` writes. Enter or **Save…** writes it as SVG, or as a PNG rasterised from that SVG at a chosen dpi, defaulting to `<part>/figures/`. Needs the uv environment (`uv run python tools/crop_gui.py [<part>] [--page N]`). |
| `restructure_brief.md` | The brief for a stronger model (Sonnet) to convert layout tables to markdown, rebuild interleaved two-column pages and promote headings, over a page range. Each agent writes its range to a separate file. |
| `build_index.py` | Rebuilds `datasheets.db`, the search index, from every part folder. Run it after any change to a part. |
| `query_index.py` | The query interface agents use. `AGENTS.md` at the collection root documents it. |
| `splice_pages.py` | Merges range files back into an extraction. Refuses ranges whose pages do not line up, reports numbers a page dropped, and writes only with `--apply`. |

`RENDER_DPI` in `extract_datasheets.py` and `crop_figure.py` must be the same.

## Procedure

1. Make the folder `<C>/` and put `<C>.pdf` in it. The PDF name must match the folder name. Note the fitted variant, which step 8 needs and the datasheet cannot supply.

2. Extract. Use a renders directory outside the collection:

   ```sh
   python3 -I tools/extract_datasheets.py . <renders-dir>
   ```

   The script prints the page and image count for each new part. A part with zero images usually has vector figures only. Haiku crops those in step 4.

3. Decode shifted labels. Run the decoder without `--apply`, read every line it prints, then run it again with `--apply`:

   ```sh
   python3 -I tools/decode_shifted_labels.py . /usr/share/dict/words
   python3 -I tools/decode_shifted_labels.py . /usr/share/dict/words --apply
   ```

   Each line shows a label before and after, for example `'7HPSHUDWXUH' -> 'Temperature'`. Run it before Haiku, so the clean-up reads real labels. A page reported as `mixed encoding` is left as it is for step 5.

4. Clean with Haiku. Start one agent per part, with model `haiku` and this prompt:

   > Read `tools/haiku_instructions.md` and follow it exactly. Your chip code is: `<C>`. Your renders directory is: `<renders-dir>`.

   Claude Code runs at most 20 subagents at once. Start more as slots free up. A 50-page TI datasheet takes about 6 minutes and 200k tokens.

5. Check. Run the audit, then read the detail for every part it flags:

   ```sh
   python3 -I tools/audit_extractions.py . /usr/share/dict/words
   python3 -I tools/audit_extractions.py . /usr/share/dict/words --detail
   ```

   | Column or flag | Action |
   |---|---|
   | `PAGE-HEADINGS` | Restore the file from the agent's backup in `<renders-dir>/../work/<C>/` and run the agent again. |
   | `SHRUNK` | Read the dropped numbers. Footers and dates are expected. A dropped spec value is a defect. |
   | `num-added` | Check each one against the PDF. Restored superscripts and LaTeX are expected. |
   | `raw-imgs` above 0 | Raw `pdfimages` files are left over. Either the image pass did not finish, or a delete was blocked. |
   | `tsv-broken` above 0 | `figures.tsv` names a file that does not exist. |
   | `garbled-pages` above 0 | Symbol-font glyphs are left. Run a Haiku agent with `haiku_symbols.md`, giving it those pages plus the electrical-characteristics pages, where µ read as m is most likely. A list bullet in a private-use character also counts, so a high count on every page usually means bullets, not maths. |
   | `equation-pages` above 0 | Equations are still layout text. Run a Haiku agent with `haiku_equations.md` on those pages and the pages either side, where the "where" lists and worked examples sit. The agent skips table footnote markers the check mistakes for equation numbers. |
   | `maths-errors` above 0 | The LaTeX will not render: an unpaired `$$`, unbalanced braces, or LaTeX inside a ```text fence. Inside a fence, replace the LaTeX with the Unicode character. Otherwise fix the block by hand from the page render. |
   | `shifted-pages` above 0 | Shifted labels are left that the decoder can fix. Run step 3 again. |
   | `control-pages` above 0 | Control characters are left, from a font no fixed shift decodes: a subset font numbered by first use, a label that mixes two fonts, or a lone symbol glyph. Run a Haiku agent with `haiku_transcribe.md` on those pages. |
   | `NO-TSV` | The image pass did not finish. Send the agent back. |

   The fix passes run in this order, because each later check reads the output of the one before: decode, clean-up, symbols, equations, transcription. Run the audit again after each pass. The part is done when `PAGE-HEADINGS`, `raw-imgs`, `tsv-broken`, `garbled-pages`, `equation-pages`, `maths-errors`, `shifted-pages` and `control-pages` are all clear, and every remaining flag has been read and explained.

6. Spot-check crops. Open about five crops per part, including every package drawing and any figure the report flags as uncertain. Check that each crop holds the whole figure and that the name matches the caption.

7. Read `<C>_extraction_report.md`. If the agent stopped early, send it back with the list of what it skipped. The text "not done", "skipped" or "was not cropped" in a report means it stopped early.

8. Write the summary. Rebuild the index first, so the agent can navigate the extraction with `query_index.py`. Start one agent with model `sonnet`, because the summary needs judgement about which values matter. Use this prompt:

   > Read `tools/summary_brief.md` and follow it exactly. Chip code: `<C>`. Renders directory: `<renders-dir>`. Fitted variant: `<variant, or "the only one">`.

   Then check it:

   ```sh
   python3 -I tools/check_summary.py <C>
   ```

   The checker must report no errors, except those listed under `## Known issues` in `<C>_extraction_report.md`. Each entry quotes the error, says why the datasheet causes it, and cites the page. Do not relax the checker or edit the summary to clear one. A number it cannot find on a drawing page is a warning: confirm it on the render. Read the review checklist yourself. It is the section a later reviewer relies on, and no script can judge whether it is complete.

9. Rebuild the index, then check the new part is in it:

   ```sh
   python3 -I tools/build_index.py . datasheets.db
   python3 -I tools/query_index.py datasheets.db parts --text <C>
   ```

   Check its category and manufacturer. Both are guessed from the summary's title and the datasheet text. If either is wrong, fix the rules in `build_index.py`.

## Vector figures and curves

A vector PDF keeps its graphs as stroked paths, not pixels. The PNG crops lose the curve data; these two tools keep it.

Inspect one page. `--stroked` drops filled text and logos, and `--min-points` hides gridlines and legend samples:

```sh
python3 -I tools/pdf_vector_paths.py parts/<C>/<C>.pdf <page> --stroked --min-points 3
python3 -I tools/pdf_vector_paths.py parts/<C>/<C>.pdf <page> --svg-out /tmp/page.svg
```

Extract every plot on a page, or a range of pages. Without `--write` it only reports the frames, tick-label fits and curve names:

```sh
python3 -I tools/vector_graphs.py parts/<C> --page 12
python3 -I tools/vector_graphs.py parts/<C> --page 10-13 --write
```

`--write` puts the files in `parts/<C>/figures/` by default. The names reuse the stem of the matching `figures/figures.tsv` row, so `fig01_driver-....png` gets `fig01_driver-....svg` and `fig01_driver-...._curves.csv`. Use `--out-dir` to write elsewhere, and `--margin-left`, `--margin-top`, `--margin-right` and `--margin-bottom` to change the crop. The crop stops before a neighbouring plot frame.

What it does:

- A plot frame is a rectangle of stroked lines, written as one closed path, four separate lines or several two-sided paths. It needs at least three numeric tick labels on each axis.
- Tick labels come from `pdftotext -bbox`, so they share the SVG page coordinates. SI suffixes such as `1k` and `10k` are read as values.
- A linear fit is tried first, then a logarithmic fit. A label far off the line is dropped, which repairs merged labels such as `45` for two ticks `4` and `5`.
- A curve that runs past the frame is clipped to the plot area before it is written, matching the page render.
- A figure number may look like `5-10`, `2-1:` or `图 4.`.
- A curve is an open stroked path spanning more than 40 points. A two-point path counts only when it is diagonal, so gridlines and legend samples are excluded. Closed five-point rectangles are legend boxes. Short coloured samples give the legend names, such as `VOH` or `VIN=5V`.
- The CSV holds axis values, not page points. Check the axis titles on the page: the tool does not guess units.

Limits:

- A raster figure has no vector paths. Keep the `pdfimages` or crop route for those pages.
- A boxed schematic can look like a plot frame, but it has no tick labels and is skipped.
- A graph whose tick labels are not numeric, or whose axis is neither linear nor log, gets an SVG crop and no CSV.
- Some PDFs draw a curve as a filled shape rather than a stroke. The tool finds no curve there; save the page SVG with `pdf_vector_paths.py --svg-out` instead.
- The values are the plotted typical values, not guaranteed limits. A summary must say that and cite the figure page.

## Known failure modes

- **Symbol fonts.** Some vendors (onsemi, NXP, some TI, Vishay) use a symbol font that `pdftotext` decodes wrongly, so µA reads as mA. The brief has Haiku confirm each glyph on the render and write it in LaTeX. The audit counts pages where the patterns are left.
- **Equations.** `pdftotext` breaks a displayed equation into layout fragments: bracket pieces (`¨ ¸ © ¹`), `´` or ` u ` for ×, and flattened exponents (`106` for $10^6$). The clean-up brief tells Haiku to keep unreadable text as it is, so equations survive the first pass unchanged. The `equation-pages` check finds numbered equations and bracket pieces. It does not find an unnumbered equation with no `=`, so read the equation section of any design-heavy datasheet (chargers, converters, references) as well.
- **Unmapped fonts.** A font with no ToUnicode map, usually a CID font with Identity-H encoding, makes `pdftotext` emit glyph indices instead of characters. In TrueType's standard glyph order these sit 29 below the real codes, so `7HPSHUDWXUH` is "Temperature" and digits land on control characters. `decode_shifted_labels.py` finds the shift from the control-character text and decodes it. It refuses three cases, which the audit then flags as `control-pages`: a subset font numbered in order of first use, which has no fixed shift; a label that mixes two fonts, such as a real "100" beside a shifted "000"; and a page where most segments do not decode cleanly. `pdffonts` shows the cause: `uni` reads `no`. Neither the decoder nor the audit sees a short shifted code with no control characters that does not decode to a word, such as ST's figure tag `*$06(&` for "GAMSEC". After decoding a part, search its extraction for lines with no lower-case letters that the decoder printed nothing for. A `Syntax Warning` about Type 3 glyphs is a related sign.
- **Rewording.** Haiku sometimes summarises chart labels or replaces them with an image link. The brief forbids it. The audit shows it as dropped numbers on graph pages.
- **Table conversion.** Haiku converts simple tables well. Electrical-characteristics tables with merged condition cells usually stay in ```text fences. To get them structured, run a second pass with a stronger model on those pages only.
- **Long datasheets.** Over about 90 pages, Haiku tends to fence every table and convert none. Split the work by page range across several agents if you need structured tables.
- **Write failures.** An agent's Python rewrite can empty the file. The backup in step 0 of the brief makes this recoverable, and the audit catches it.
- **Blocked deletes.** If the permission mode blocks `rm`, junk images stay and the audit shows them as `raw-imgs`. Delete them by hand.

## Follow-up actions

Open work on the current collection, as of 2026-10-21. Re-run the audit before starting, because the list goes stale as parts are fixed.

### Restructure pass

Use it where Haiku left tables as layout text or columns interleaved.

1. Back up the extraction to `<renders-dir>/../work/<C>/<C>_textextraction.prerestructure.md`.
2. Split the part into page ranges of about 25 pages. Start one Sonnet agent per range with this prompt:

   > Read `tools/restructure_brief.md` and follow it exactly. Chip code: `<C>`. Renders directory: `<renders-dir>`. Page range: `<A>` to `<B>`. Output file: `<renders-dir>/../work/<C>/pages_<A>-<B>.md`

3. Check that the extraction has not changed since the backup, then run the splice without `--apply`. Every page must report no dropped numbers.

   ```sh
   python3 -I tools/splice_pages.py <C>/<C>_textextraction.md <range files...>
   ```

4. Compare at least three tables against their renders, one from each range. Agents do not always view every render, even though the brief requires it.
5. Run the splice with `--apply`, then run the audit.

A 26-page range takes Sonnet about 3 minutes and 90k to 130k tokens.

### Remaining issues

| Part | Issue | Action |
|---|---|---|
| LPC55S69JBD100K | No table converted, 230 layout blocks fenced. | Restructure pass, starting with the electrical characteristics on pages 72 to 107. |
| LP5569RTWR | Seven blocks on pages 6 to 8 still fenced. | Restructure pass on pages 6 to 8. |
| MX25V1606FM1I03, LPS22HBTR, SN74AUP1G126DCKR, TLV9361IDBVR, THVD1450D, ESDS552DBZR, STD16NF06LT4, PJA3449_R1_00001, STM6510RCACDG6F, LC76GPAMD | Electrical-characteristics tables left fenced. Each report names the pages. LC76GPAMD has Table 6, the pin description on pages 20 to 22, and Table 8 on page 37. | Restructure pass on the fenced pages only. |
| BAT54CLT3G, BC817-40LT3G, CDSOT23-0502B, SMAJ24A, TLV9361IDBVR, VSSAF3M63-M3_H | Audit flags `SHRUNK`. The first pass dropped chart tick labels and drawing callouts, and on some pages replaced them with an image link. No spec value is missing. | Restore the dropped text from fresh `pdftotext` output for the graph and drawing pages, if the labels are wanted in search. |
| MCP1502T-10E_CHY | Two Microchip logos left in `images/` (`-001-000.png`, `-030-001.png`), because the permission mode blocked the delete. | Delete by hand. |
| REF35300QDBVR | One resistor label on page 1 has lost its Ω entirely. | Add it from the render. |
| SN74AUP1G126DCKR | `equation-pages` flags page 6, but it holds table footnote markers, not an equation. | None. The audit has no way to clear a confirmed false positive, so it is registered under `## Known issues` in the part's extraction report. |
| All parts except LC76GPAMD | The "Problems left unfixed" section of each `_extraction_report.md` predates the symbol, equation and transcription passes, so it lists issues that are now fixed. | Rewrite each report from the current audit output. |
| All parts | The equation check misses unnumbered equations that have no `=`. | Read the design sections of chargers, converters and references by eye. |
| 18 summaries | `check_summary.py` reports no errors beyond the registered known issues, but warns about ASCII unit spellings (`uA`, `+/-`) in 18 summaries and 9 table rows without a citation, mostly `Errata` and `Power sequencing` rows. | Fix the spellings. Cite or remove each uncited row. |
| LTST-C193KRKT-5A, MCP6L01T-E_LT, PJA3449_R1_00001, SN74AUP1G126DCKR, TS5A9411DCKR | `check_summary.py` warns that numbers on drawing pages are not in the text: LTST derating values on page 7, land-pattern and package dimensions, and `MO-203` on the SN74 and TS5A package pages. | Confirm each number on the render. |

