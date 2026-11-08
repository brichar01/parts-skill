# Clean text extraction

The source is `parts/<C>/<C>.pdf`. The output is `parts/<C>/text_extraction.md`, one
`## Page N` section per PDF page, with page N always matching page N of the PDF. Every
citation in `summary.md` and `footprint.yaml` depends on that, so a page heading is never
renumbered, merged or moved.

For a long document, `text_extraction.md` becomes an index and the text lives in
`parts/<C>/text/*.md`, one file per chapter. Each chapter file keeps the original page
headings, so the index and the chapter files together still cover every PDF page.

The raw file comes from `pdftotext -layout`. It is a starting point, not the deliverable.

## Procedure

### 0. Back up first

```sh
mkdir -p ".work/$C"
cp "parts/$C/text_extraction.md" ".work/$C/text_extraction.orig.md"
```

Restore from that copy if a rewrite empties or truncates the file.

### 0b. Split by chapter when the document is long

Split when the extraction is longer than about 40 pages or 2,000 lines. Use the datasheet's
table of contents to author `parts/<C>/chapters.tsv`:

```text
file	start_page	end_page	title
00_front-matter.md	1	7	Front matter
01_revision-history.md	8	8	1 Revision history
```

Rules for the chapter map:

- Use the top-level chapters. Do not split a page in two. A section that starts in the middle
  of a page stays with the chapter that owns that page, even if the next heading appears on
  it.
- The rows must cover pages 1 to N exactly once and in order. The tool refuses a gap, an
  overlap or a page past the end.
- The `file` cell is a plain Markdown file name, with no directory separator.
- The title is the heading as printed, or `Front matter` for the cover, abstract and contents.

Split the extraction:

```sh
python3 -I tools/split_chapters.py "parts/$C/text_extraction.md" \
    "parts/$C/chapters.tsv" --replace
```

This writes `parts/<C>/text/*.md` and replaces `text_extraction.md` with an index that links
to each chapter. Each chapter file keeps its `## Page N` sections and adds only a chapter
heading and a source link. The raw extraction is in `.work/<C>/` from step 0.

Clean the chapter files in place, one chapter at a time. Do not use the index as the cleaning
target.

If a chapter is still long, split it at its next-level headings and keep the chapter file as an
index:

```sh
python3 -I tools/split_at_sections.py "parts/$C/text/07_system-features.md" \
    --out-dir "parts/$C/text" --prefix 07 --pdf "$C.pdf" \
    --name 7.1=system-monitor --name 7.2=pof
```

A section that starts in the middle of a page shares that boundary page with the previous
section. The page heading stays with the previous file, so pages are never duplicated.

### 1. Mechanical pass

Run the conservative cleaner over the chapter files (or the single extraction):

```sh
python3 -I tools/clean_extraction.py "parts/$C/text/"*.md
```

It removes running headers and footers, promotes numbered headings, joins wrapped prose, and
fences layout tables that it cannot convert mechanically. It never drops a non-furniture line
and never changes a `## Page N` heading.

Two small passes fix the most common inline formatting:

```sh
python3 -I tools/expand_lists.py "parts/$C/text/"*.md
python3 -I tools/join_list_continuations.py "parts/$C/text/"*.md
```

The first turns `• One • Two • Three` into a Markdown list. The second joins a wrapped list
item back into one line. Review the result and convert the important tables to Markdown by
hand. Leave a dense register or bit-field table in a `text` fence rather than inventing a
column mapping, and record it in the extraction report.

### 2. Fix the structure, page by page

Keep every `## Page N` heading, in order. Never move text from one page to another or from one
chapter file to another.

- **Columns.** Where a two-column page is interleaved line by line, rebuild it as the left
  column in full, then the right column. Join each paragraph's wrapped lines into one line.
- **Headings.** Promote numbered section headings to `###`, for example
  `### 3.1 Command Structure`, and their sub-sections to `####`.
- **Tables.** Turn each table into a markdown table. Put the caption, for example
  `**TABLE 3-12: ...**`, as a bold line above it. Read the column structure from the page
  render. Repeat a spanning cell in each row, or leave it blank only when the meaning is
  still clear. Put footnotes below the table. A register table with bit-field rows gets one
  row per bit or bit range. Accuracy and readability matter more than preserving the layout:
  a table with slightly different column widths is better than a fence.
- **Uncertain tables.** If a table still cannot be mapped to columns with certainty, even
  after looking at a crop, leave it as layout text inside a ````text` fence and record it in
  the extraction report. Do not guess.
- **Drawing text.** Remove the floating labels that sit on a block diagram, schematic, box
  label, package drawing or PCB layout. Keep the `Figure N: caption` line. Keep the axis
  labels, tick values and callouts on a graph, because they carry data. For a page that holds
  only drawing labels, the fence stripper removes them:

  ```sh
  python3 -I tools/strip_page_fences.py "parts/$C/text/09_hardware-and-layout.md" --pages 161-164
  ```

  Check the page for a table first. A bill-of-material table can share a page with a drawing,
  and it must not be stripped with the labels.
- **Contents pages.** Drop the table of contents and the list of figures. Keep the
  `## Page N` headings with a short note. A later tool regenerates the contents.
- **Running headers and footers.** Remove repeated page furniture such as `www.ti.com`,
  copyright lines, document numbers and "Submit Document Feedback". Running headers and
  footers, contents pages and drawing labels are the only text that may be deleted.

### 3. Restore symbols and equations

The text uses Obsidian math syntax: `$...$` inline and `$$...$$` display.

- Some PDFs use a symbol font that `pdftotext` decodes wrongly. Typical readings are `m` for
  `µ`, `W` for `Ω`, `q` for `θ`, `Ÿ` for `Ω`, `'` for `×`, and private-use characters. Open
  the page render for every suspect glyph before changing it. A real `mA` stays `mA`.
- Write a confirmed symbol as LaTeX: `10 $\mu$A`, `2.0 k$\Omega$`,
  `$R_{\theta JA}$`, `$7 \times 7$ mm`, `$\geq$`, `$\pm$`. Use the same form for
  subscripted symbols such as `$V_{IN}$` and `$I_{Q}$`.
- Rewrite every numbered or displayed equation as a display block with its number as a tag:

  ```md
  $$
  V_{OUT} = V_{REF} \left(1 + \frac{R_1}{R_2}\right) \tag{3}
  $$
  ```

  Build the equation from the page render, not only from the text layer. Keep every symbol,
  constant and subscript as printed.
- Restore superscripts the text layer flattened, for example `1013` to `$10^{13}$`, only when
  the render confirms it.
- Do not put LaTeX inside a ````text` fence, because it does not render there.

### 4. Keep the content

- Never invent, reword, summarise or drop content.
- Keep every number, unit, min/typ/max cell, footnote marker and sentence.
- Keep chart labels, axis ticks and drawing callouts as text, even when the same figure is
  also cropped.
- Do not replace text with an image link.
- Keep existing LaTeX and image links as they are.

## Known failure modes

- **Symbol fonts.** onsemi, NXP, some TI and Vishay datasheets use a symbol font that
  `pdftotext` decodes wrongly, so `µA` can read as `mA`. Confirm each suspect glyph on the
  render and write it in LaTeX.
- **Equations.** `pdftotext` breaks displayed equations into fragments: bracket pieces, `´`
  or ` u ` for `×`, and flattened exponents. The first pass may leave them unreadable. Fix
  them from the render.
- **Unmapped fonts.** A font with no ToUnicode map makes `pdftotext` emit glyph indices.
  In TrueType's standard order the codes are shifted, so `7HPSHUDWXUH` is `Temperature` and
  digits land on control characters. `pdffonts` shows the cause as `uni: no`. There is no
  decoder in this skill; read the page render and transcribe the affected labels, or record
  the page under `## Known issues` in the extraction report.
- **Table conversion.** Simple tables convert well. Electrical-characteristics tables with
  merged condition cells often stay fenced. A second pass over those pages is usually needed.
- **Long datasheets.** Over about 90 pages, a single pass tends to fence every table and
  convert none. Split by page range if the source is that long.
- **Write failures.** A rewrite can empty the file. The backup in step 0 makes that
  recoverable.

## Check before you finish

1. Compare the page count:

   ```sh
   pdfinfo "parts/$C/$C.pdf" | grep '^Pages:'
   grep -c '^## Page ' "parts/$C/text_extraction.md"       # unsplit extraction
   grep -h '^## Page ' "parts/$C/text/"*.md | wc -l         # split extraction
   ```

   The numbers must match, and the headings must run 1 to N with no gaps. For a split
   extraction, `chapters.tsv` must cover every page exactly once; the split tool checks this
   before it writes.

2. Compare the numeric tokens per page with fresh `pdftotext -layout` output. A small script
   in `.work/$C/` is enough:

   - Extract numbers from each page of the cleaned file and from the same page of the raw
     output.
   - Missing numbers are usually running footers and chart ticks. A missing specification
     value is a defect.
   - Added numbers are usually restored superscripts and equations. Confirm each one.

3. Open the render for every page you changed and for every electrical-characteristics and
   package page.

4. Write a short extraction report at `parts/<C>/extraction_report.md` only when there is a
   real known issue to record. Quote the problem, say why the datasheet causes it, and cite
   the page. Do not use the report to excuse unfinished work.

## Review gate

Finish this stage by presenting Gate 2 in `SKILL.md`: the chapter list with page ranges and
line counts (or the single file), page coverage, restored content, fenced tables, known issues
and diff size. Stop. Do not begin the figures until the user approves the text.
