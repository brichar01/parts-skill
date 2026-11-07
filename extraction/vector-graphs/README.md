# Vector graph extraction run

`summary.tsv` has one row per part: page count, run time, figures reported by
`vector_graphs.py`, SVG files, calibrated CSVs, and CSV files skipped because an axis did not
fit a linear or log scale.

Each `<part>.log` is the full output for that part, and `<part>.status` holds the page count,
exit status and run time. The page SVG for 03N06 is here because its plots are filled shapes,
not strokes, so `vector_graphs.py` found no curves.

Parts with no figures:

```text
VSSAF3M63-M3_H  TS5A9411DCKR  STM6510RCACDG6F  STD16NF06LT4  PJA3449_R1_00001
nPM1300_PS      MX25V1606FM1I03  MCP2221AT-I_ST  MAX31888ALT+T  LTST-C193KRKT-5A
LPS22HBTR       LC76GPAMD  G6N02L  BL54L15  ADC101C027CIMK  03N06
```

Known reasons for three of them:

- ADC101C027CIMK: the plots on page 12 are raster images, not vector paths.
- 03N06: the curves on page 4 are filled shapes, not stroked paths.
- nPM1300_PS: the plots have vector frames and curves, but their tick labels are glyph
  outlines with no text, so there is nothing to calibrate against.

Start the audit with the rows where `csv_skipped` is non-zero, then the zero-figure parts.
