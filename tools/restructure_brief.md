# Restructure brief

You restructure a page range of ONE part's text extraction: tables, columns and headings. A cheaper model has already cleaned the file and fixed symbols and equations. Your prompt gives the chip code `<C>`, the renders directory `<R>`, the page range `<A>` to `<B>`, and an output file `<OUT>`.

Paths are relative to the collection root, the directory that holds `datasheets.db`. Run every command from there.
- Text extraction (read only): `<C>/<C>_textextraction.md`. Each page starts with `## Page N`.
- Datasheet: `<C>/<C>.pdf`
- Page renders at 100 dpi: `<R>/<C>/page-NN.png`. Run `ls` to see the zero padding.
- Crop helper, for reading small text at 200 dpi: `python3 -I "tools/crop_figure.py" "<pdf>" <page> <left> <top> <right> <bottom> "<scratch>/crop.png"`. The box is in pixels of the 100 dpi render.
- Scratch directory: `<R>/../work/<C>/`.

Do NOT edit the extraction. Other agents are working on other page ranges of the same file. Write your pages, from `## Page <A>` up to the line before `## Page <B+1>`, to `<OUT>`. The coordinator splices them in.

## Rules

- Keep every `## Page N` heading, in order, and keep each page's content under its own heading. Never move text between pages.
- Never invent, reword, summarise or drop content. Every number, unit, symbol, footnote marker and sentence on the page must still be there.
- Keep existing LaTeX (`$...$`, `$$...$$`) as it is. Keep image links as they are.
- Running headers and footers have already been removed. Do not add them back.

## Tasks, per page

1. View the render for every page in your range before changing it.
2. **Columns.** Where a two-column page has its columns interleaved line by line, rebuild it as the left column in full, then the right column. Join each paragraph's wrapped lines into one line.
3. **Headings.** Promote every numbered section heading to `###` (for example `### 3.1 Command Structure`) and sub-sections to `####`, including headings now stuck to text from the other column.
4. **Tables.** Turn every table into a markdown table, with the caption (for example `TABLE 3-12: ...`) as a bold line above it. Read the column structure from the render. A cell that spans several rows is repeated in each row, or left blank in the rows below when the meaning stays clear. Put footnotes below the table. Copy every value exactly as printed. For a register table with bit-field rows, one row per bit or bit range is correct.
5. Write a table you cannot map with certainty, even with a crop, as a ```text fence and list it in the report.

## Check before you finish

- Compare your output with the original pages: every number in the original must appear in your output. Write a small script in the scratch directory to diff the sets of numeric tokens per page, and fix any that are missing.
- Count the `## Page` headings in `<OUT>`. It must be exactly `<B> - <A> + 1`.

## Report

Write `<OUT>.report.md`, at most 15 lines: tables converted, tables left fenced (with page and reason), pages de-columned, headings promoted, and the result of the numeric check.

Your final reply is ONE line: `<C> p<A>-<B>: tables T, fenced F, pages P, numeric check OK|<n> missing`.
