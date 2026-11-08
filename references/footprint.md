# Footprint YAML brief

The output is `parts/<C>/footprint.yaml`. It is the source of truth for the footprint. Start
from `assets/footprint.yaml`. The full contract is `references/footprint-grammar.md`; read it
before authoring. House constants are in `house/footprint-rules.yaml`. Open the package
drawing and land-pattern crops in `parts/<C>/figures/` while filling the dimensions, so the
values come from the drawing rather than from a text extraction artefact.

The generator and validator live in `kicad-minimal-mcp`. This skill stops at the YAML. Do not
emit a `.kicad_mod` unless the user explicitly asks for one.

## What the file must do

It must let a validator answer two questions without trusting the author:

1. Can every dimension printed on the datasheet be re-derived from the emitted footprint
   geometry?
2. Does the footprint comply with the house footprint standards?

A dimension is declared once, with its datasheet value, page, tolerance and an observation
expression. Geometry is generated from those dimensions. The two are separate, so a footprint
that disagrees with its datasheet fails its own build.

## Authoring order

1. **Choose the fitted package.** Decode the orderable part number and name the variant. The
   summary covers the same variant.
2. **Choose the package family and generator.** The grammar defines `chip@1`, `dual@1`,
   `quad@1`, `sot@1`, `power@1`, `grid@1`, `axial@1`, `radial@1`, `header@1` and `custom@1`.
3. **Fill `source`.** Datasheet file, document number, revision and the package, land and
   drawing pages.
4. **Fill `package`.** Pin count, pin-1 corner, numbering direction, rows when numbering is
   `row_major`, stagger, aliases such as `{EP: 17}`, and polarity for a polarized two-terminal
   part.
5. **Choose `land.mode`.** Use `datasheet` when the vendor prints a recommended land pattern.
   Use `ipc` only when it does not, and record the density.
6. **Declare `datum`.** `footprint_origin` is normally `pad.1.center`; `dimension_datum` is
   normally `body.center`.
7. **Fill `dimensions`.** One node per printed value the footprint can express. Every node
   needs `value`, `tol`, `class`, `quantity`, `scope` and `source`. Add `observe` unless the
   node is listed under `exceptions`. Use `scope: component` for the package drawing and
   `scope: land` for the recommended pattern.
8. **Fill `geometry`.** Bind dimensions to generator parameters. Every length is `dim.*` or
   `const.*`. The only literals allowed are `land.grid` and `format.quantum`.
9. **Declare `over_determined`.** Add the redundancy relations the drawing implies, such as
   pitch equal to land width plus gap.
10. **Declare `exceptions`.** A value that cannot be expressed gets a reason, a `kind`
    (`3d-only`, `land-only`, `not-representable-in-2d`, `not-in-item-model`) and a source.
11. **Declare `deviations`.** A house-rule override gets a value, a reason and a source. It
    renders as `pass-with-deviation`, never as a plain pass.
12. **Cross-check the summary.** Package, pin count, fitted variant, land-pattern page and
    package dimensions must agree with `summary.md`.

## Altium reference footprints

If the vendor supplies a reference layout `.PcbDoc`, extract the placed footprint instead of
guessing the land geometry:

```sh
uv run --with altium-monkey python tools/altium_footprint.py \
    "path/to/reference.PcbDoc" --designator U1 --out-dir "parts/$C/altium"
```

The tool writes `<footprint>.PcbLib` and `land-pattern.tsv`. Use the pad table as land geometry
evidence and cite the PcbDoc path in the YAML `source`. The extracted PcbLib is not a KiCad
footprint. It is the vendor's land pattern in Altium form.

## Dimension rules

| Field | Rule |
|---|---|
| `value` | The number as printed, in the unit of `quantity` |
| `tol` | Absolute tolerance, or a tier name from the house rules |
| `class` | `nominal`, `min`, `typ`, `max` or `ref`. Only `nominal` is safe as a construction input. `min`, `max` and `ref` are observations or limits; the grammar's I2 rule forbids using a `min` or `max` value to place geometry |
| `quantity` | `length`, `angle`, `count` or `area` |
| `scope` | `component`, `land`, `courtyard`, `silk` or `fab` |
| `datum` | Only when it differs from `datum.dimension_datum` |
| `source` | Page, figure or table, or `house`, or `derived: <arithmetic>` |
| `observe` | A grammar expression over emitted geometry. Omit only with an exception |
| `kind` | `direct` or `derived` |
| `bounds` | `{min: dim.x_min}` or `{max: dim.x_max}` for asymmetric tolerances |

Two authoring mistakes to avoid:

- A land-pattern value cited to the component drawing. It makes the footprint too small.
- A `min` or `max` value used to place a pad. Declare a nominal in `intermediates` and let the
  extreme appear as an observation bound.

## Geometry rules

- No bare numbers. Use `dim.*` for datasheet values and `const.*` for house values.
- The generator owns the parts that must not vary: courtyard derivation, silk and assembly
  outlines, reference and value placement, mask and paste expansion, UUIDs and rounding.
- The courtyard is a union of the 3D body and pads plus `const.courtyard_margin`.
- Silk and assembly outlines use the maximum package dimensions.
- Mask expansion is `mode: rule`, not a fixed zero or a guessed number.
- No `Edge.Cuts` graphics. The board outline belongs to the board.

## Forbidden shortcuts

- Do not measure the footprint and then write the dimension from the measurement. The
  observation would always pass. The value must come from the datasheet.
- Do not use a dimension with no source.
- Do not leave a dimension with neither `observe` nor an `exception`.
- Do not use an `unverified` house constant. `provisional` passes with a warning.
- Do not copy a land pattern from a similar part. Each node cites its own page.

## Check before you finish

1. Every dimension has a source, a class, a tolerance and an observation or an exception.
2. Every `dim.*` and `const.*` reference resolves.
3. Every `pad:<n>` reference is inside `package.pins` or an alias.
4. Every generator parameter is bound.
5. Every exception has a reason, a kind and a source.
6. Every deviation has a reason and a source.
7. The summary's package row, pin count and land-pattern page agree with the YAML.
8. The package drawing and land-pattern pages in the PDF match the values on the page each
   node cites. Read them on the render, not only in the text layer.

## Review gate

Finish this stage by presenting Gate 5 in `SKILL.md`: package family and generator, land mode,
dimension coverage, every exception and deviation, and the cross-check against the summary.
Stop. Do not begin the final checks until the user approves the footprint.
