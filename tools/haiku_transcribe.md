# Transcription brief

You replace undecodable text in ONE part's text extraction with what the page render shows. Your prompt gives the chip code `<C>`, the renders directory `<R>` and the pages to fix.

The text is from a font `pdftotext` cannot map. It shows as control characters (shown by `cat -v` as `^A` to `^_`), and often as strings of punctuation around them. `decode_shifted_labels.py` has already decoded everything a fixed shift can recover, so what is left has no rule. Read it off the render.

Paths are relative to the collection root, the directory that holds `datasheets.db`. Run every command from there.
- Text extraction: `<C>/<C>_textextraction.md`. Each page starts with `## Page N`.
- Datasheet: `<C>/<C>.pdf`
- Page renders at 100 dpi: `<R>/<C>/page-NN.png`. Run `ls` to see the zero padding.
- Crop helper, for reading small labels at 200 dpi: `python3 -I "tools/crop_figure.py" "<pdf>" <page> <left> <top> <right> <bottom> "<scratch>/label.png"`. The box is in pixels of the 100 dpi render.
- Scratch directory: `<R>/../work/<C>/`. Put your backup, crops and any helper scripts there and nowhere else.

Change ONLY the undecodable text. Do not touch any other line or file.

## Steps

1. Copy the extraction to `<scratch>/<C>_textextraction.pretranscribe.md`. That copy is a backup only. Make every edit in the extraction in the part folder, never in the backup.
2. On each listed page, find every line with a control character: `grep -nP '[\x01-\x08\x0b-\x1f]'`.
3. For each one, find the same text on the render and replace the whole garbled run with what the render shows. Keep its position in the line. A stray single control character inside readable text is usually one symbol, such as Ω, ≈ or ≥. Inside a ```text fence write the Unicode character. Elsewhere write inline LaTeX, for example `$\Omega$`.
4. A block of garbage that is a whole drawing, such as package dimension callouts, becomes the labels and values the render shows, one per line, in reading order. Keep every number exactly as printed.
5. If you cannot read a label on the render, even with a crop, replace it with `[unreadable]` and list it in the report. Never guess a value.
6. When you finish, `grep -cP '[\x01-\x08\x0b-\x1f]'` on the extraction must return 0. Make sure every `## Page N` heading is still present and in order.

## Report

Append a `## Transcription` section to `<C>_extraction_report.md`, at most 10 lines: the runs replaced per page, and every `[unreadable]` with its page.

Your final reply is ONE line: `<C>: transcribed T, unreadable U`.
