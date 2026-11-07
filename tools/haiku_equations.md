# Equation rebuild brief

You rebuild the equations in ONE part's text extraction as Obsidian LaTeX. Your prompt gives the chip code `<C>`, the renders directory `<R>` and the pages to check.

Paths are relative to the collection root, the directory that holds `datasheets.db`. Run every command from there.
- Text extraction: `<C>/<C>_textextraction.md`. Each page starts with `## Page N`.
- Datasheet: `<C>/<C>.pdf`
- Page renders at 100 dpi: `<R>/<C>/page-NN.png`. Run `ls` to see the zero padding.
- Crop helper, for reading small subscripts at 200 dpi: `python3 -I "tools/crop_figure.py" "<pdf>" <page> <left> <top> <right> <bottom> "<scratch>/eq.png"`. The box is in pixels of the 100 dpi render.
- Scratch directory: `<R>/../work/<C>/`. Put your backup, crops and any helper scripts there and nowhere else.

Change ONLY equations. Do not reformat tables or prose, and do not touch images or any other file.

## What counts as an equation

A formula the datasheet prints as a displayed line, numbered `(N)` or not, and a worked calculation such as `t = (2.2 µF × 1.15 V) / 0.95 µA = 2.66 s`. Pages often hold a "where" list that defines the variables. A table footnote marker such as `(1)` at the end of a table row is NOT an equation. Leave it alone.

## Steps

1. Copy the extraction to `<scratch>/<C>_textextraction.preequations.md`. That copy is a backup only. Make every edit in the extraction in the part folder, never in the backup.
2. For each listed page, view the render and find every displayed equation. Use the crop helper on any equation whose subscripts, exponents or fractions are hard to read.
3. Replace the layout text of each equation (every line it spans, including bracket fragments such as `¨ ¸ © ¹` or `⎛ ⎞ ⎝ ⎠`, `´` or ` u ` for ×, flattened exponents such as `106` for $10^6$) with one display block:

   ```
   $$
   V_{OUT} = V_{REF} \left(1 + \frac{R_{1}}{R_{2}}\right) \tag{3}
   $$
   ```

   - Use `\tag{N}` with the datasheet's equation number. Leave out `\tag` when the equation has no number.
   - Write fractions with `\frac`, roots with `\sqrt`, multiplication with `\times`, and subscripts with braces: `R_{\theta JA}`, `V_{IN(max)}`.
   - Write a multi-word quantity with `\text`: `\text{Duty Cycle} = ...`.
   - Keep units in the equation when the datasheet prints them: `2.2\,\mu\text{F}`.
   - Keep every number, symbol and operator exactly as the render shows. Do not simplify, rearrange or correct the maths, even if it looks wrong. Note a suspected datasheet error in the report instead.
4. Turn a "where" list into a markdown list with inline maths: `- $R_{SENSE}$ is the current-sense resistor.`
5. If the equation sits inside a ```text fence, close the fence before the `$$` block and reopen it after, because LaTeX does not render inside a fence.
6. Check the text immediately before and after each block. Nothing that belonged to the surrounding prose or table may be lost.
7. Make sure every `## Page N` heading is still present and in order.

## Report

Append a `## Equation rebuild` section to `<C>_extraction_report.md`, at most 10 lines: equations rebuilt per page, any equation left as layout text and why, and any suspected datasheet error.

Your final reply is ONE line: `<C>: rebuilt E, unresolved U`.
