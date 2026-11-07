# Datasheet clean-up brief

You process ONE part. Your prompt gives the chip code `<C>` and the renders directory `<R>`.

Paths are relative to the collection root, the directory that holds `datasheets.db`. Run every command from there.
- Part folder: `<C>/`
- Datasheet: `<folder>/<C>.pdf`
- Text extraction: `<folder>/<C>_textextraction.md`. It is `pdftotext -layout` output with a `## Page N` heading per page.
- Extracted images: `<folder>/images/<C>-PPP-NNN.png`. PPP is the page number from `pdfimages -p`.
- Page renders at 100 dpi: `<R>/<C>/page-NN.png`. Run `ls` to see the zero padding.
- Crop helper: `python3 -I "tools/crop_figure.py" "<pdf>" <page> <left> <top> <right> <bottom> "<out.png>"`. The box is in pixels of the 100 dpi render. Add about 10 px of margin.
- Your scratch directory: `<R>/../work/<C>/`. Put backups and any helper scripts there and nowhere else. Other agents run at the same time and share the parent directory.

Do not touch `<C>.pdf` or `<C>_summary.md`. Do not touch any other part folder.

## 0. Back up

Copy the extraction to `<scratch>/<C>_textextraction.orig.md` before your first change. If a write ever empties or truncates the file, restore it from that copy.

## 1. Fix the text extraction in place

- Keep every `## Page N` heading. Page numbers must stay correct, because summaries cite `#page=N`. Do not move content between pages.
- Turn tables that layout mode mangled into markdown tables. Keep every number, unit, min/typ/max cell and footnote marker EXACTLY as written. If you cannot map a table to columns with certainty, leave it as layout text in a ```text fence.
- Promote section headings to `###` (for example `7.3 Feature Description`).
- Join paragraphs that are broken across lines.
- Remove repeated running headers and footers (for example "www.ti.com", "Copyright ©", "Submit Document Feedback", document numbers, product folder links). This is the ONLY text you may delete.
- Never invent, reword, summarise or replace content. Keep chart labels, axis ticks and drawing callouts as text, even when the figure is also cropped. Do not replace text with an image link.

## 2. Symbols and equations in LaTeX

The text uses Obsidian math syntax: `$...$` inline and `$$...$$` for display.

- Some PDFs use a symbol font that `pdftotext` decodes wrongly. Typical results: `m` for µ (`10 mA` where the PDF shows 10 µA), `W` for Ω (`2.0 kW`), `q` for θ (`RqJA`), `Ÿ` for Ω, `'` for ×, and private-use characters (U+E000 to U+F8FF). Open the page render for every suspect and confirm the real glyph before you change anything. A real `mA` stays `mA`.
- Write a confirmed symbol in LaTeX, inline: `10 $\mu$A`, `2.0 k$\Omega$`, `$R_{\theta JA}$`, `$7 \times 7$ mm`, `$\geq$`, `$\pm$`. Put subscripted symbols in the same form: `$V_{IN}$`, `$I_{Q}$`, `$\Delta V_{OS}/\Delta T_A$`.
- Rewrite every numbered or displayed equation as a display block, with its number as a tag:

  ```
  $$
  V_{OUT} = V_{REF} \left(1 + \frac{R_1}{R_2}\right) \tag{3}
  $$
  ```

  Build each equation from the page render, not only from the text layer. Keep every symbol, constant and subscript as printed. If you cannot read an equation with certainty, keep the original text in a ```text fence and list it in the report.
- Restore superscripts the text layer flattened, for example `1013` to `$10^{13}$`, only when the render confirms it.
- Do not put LaTeX inside ```text fences, because it does not render there.

## 3. Images

- Look at every file in `images/`. DELETE junk: logos, soft masks (all-black or all-white silhouettes), tiny decorative icons, one-pixel strips and duplicate fragments.
- Rename every kept image after its figure: `fig<number>_<short-slug>.png`, with a lowercase hyphenated slug of three to six words, for example `fig7-1_functional-block-diagram.png` or `fig3_dropout-vs-output-current.png`. If an image has no figure number, use `p<page>_<slug>.png`. Read the caption from the text extraction page.
- Find MISSED figures, which are vector graphics that pdfimages cannot see. For each page, search the extraction for a "Figure"/"Fig." caption or a page with little text, then view the page render. Crop every figure, graph, block diagram, pinout, package drawing, land pattern, stencil, typical application schematic and timing diagram that has no extracted image, and name it by the same rule. Skip pages that are only text or only tables. For a datasheet of more than 60 pages, only open renders of pages whose text has a figure caption or a "Pin Configuration", "Package", "Layout" or "Application" heading.
- Every captioned figure must end up as an image. Do not stop part-way through a long datasheet.
- After cropping, view at least every fifth crop and every package drawing to confirm the box holds the whole figure and nothing else.
- Write `images/figures.tsv` with the header `file	page	figure	caption	origin`, one row per kept image. `origin` is `pdfimages` or `crop`. Leave `figure` empty for unnumbered images.

## 4. Report

Write `<folder>/<C>_extraction_report.md`, at most 30 lines: the formatting fixes made, symbols and equations converted (counts), problems left unfixed (with page numbers), images deleted (count), images renamed (count), and figures cropped (count). If a tool or permission blocked a step, say which step.

Your final reply is ONE line: `<C>: kept K, deleted D, cropped X, latex L, unresolved U`.
