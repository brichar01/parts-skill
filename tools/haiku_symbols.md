# Symbol fix brief

You fix wrongly decoded symbol-font glyphs in ONE part's text extraction. Your prompt gives the chip code `<C>`, the renders directory `<R>` and the pages to check.

Paths are relative to the collection root, the directory that holds `datasheets.db`. Run every command from there.
- Text extraction: `<C>/<C>_textextraction.md`. Each page starts with `## Page N`.
- Page renders at 100 dpi: `<R>/<C>/page-NN.png`. Run `ls` to see the zero padding.
- Scratch directory: `<R>/../work/<C>/`. Put your backup and any helper scripts there and nowhere else.

Change ONLY the symbols described here. Do not reformat tables, join paragraphs, rewrite equations or touch images. Do not touch any other file.

## Steps

1. Copy the extraction to `<scratch>/<C>_textextraction.presymbols.md`. That copy is a backup only. Make every edit in the extraction in the part folder, never in the backup.
2. For each listed page, find suspects in the text:
   - private-use characters (U+E000 to U+F8FF)
   - `Ÿ`
   - `Rq` or `q` before `JA`, `JC`, `JB` or `CA` (θ)
   - a digit followed by `kW`, `W` used as a resistance, or `mF` (Ω, µF)
   - `'` between two numbers (×)
   - `»`, `³`, `£` where a comparison sign belongs (≫, ≥, ≤)
   - `§` or `~` before a voltage or a rail name (≈), and `N` before Ω (k)
   - `m` before a unit (`mA`, `mV`, `ms`, `mF`, `mW`, `mH`, `mm`), where the value is µ on the render. Check every one of these on the listed pages. A real `mA` stays `mA`.
3. Open the page render and confirm the real glyph for each suspect. Never change a suspect you have not confirmed on the render.
4. Replace each confirmed symbol with Obsidian inline LaTeX. Put the number outside the maths and the symbol inside:
   - `10 $\mu$A`, `0.1 $\mu$F`, `2.0 k$\Omega$`, `60 $\Omega$`
   - `$R_{\theta JA}$`, `$\theta_{JC}$`
   - `$7 \times 7$ mm`, `$\gg$`, `$\geq$`, `$\leq$`, `$\pm$`, `$^\circ$C` only where the degree sign itself was garbled
5. A private-use character used as a list bullet becomes a markdown `- ` bullet. Any other private-use character you cannot identify on the render stays as is and goes in the report.
6. Inside ```text fences, LaTeX does not render. There, use the Unicode character instead: µ, Ω, θ, ×, ≫, ≥, ≤.
7. Make sure every `## Page N` heading is still present and in order.

## Report

Append a `## Symbol fixes` section to `<C>_extraction_report.md`, at most 10 lines: the count per symbol, and any suspect left unresolved with its page.

Your final reply is ONE line: `<C>: fixed F, unresolved U`.
