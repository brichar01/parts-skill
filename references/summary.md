# Summary brief

`parts/<pn>/summary.md` is what a reviewer reads before touching the part. It answers three
questions: what the part is used for, what will destroy it, and what every pin does. Nothing
else goes in.

The datasheet is the only source. Every value, bullet and table row carries a citation to a
PDF page.

## Citation style

Use the datasheet's own section, table, figure or equation number in the label and link to
the PDF page:

```md
([p. 3](<pn>.pdf#page=3))
([Table 6-1, p. 9](<pn>.pdf#page=9))
([Figure 7-1, p. 34](<pn>.pdf#page=34))
([§7.5, p. 7](<pn>.pdf#page=7))
```

Page N is PDF page N. A citation to a page that does not exist is an error. Every table row
needs a `Source` cell, unless the row says `Not stated in the datasheet.`

## Structure

```md
# <pn> summary

Source: "<datasheet title>", <manufacturer>, document <number>, <revision and date> ([p. 1](<pn>.pdf#page=1)).

<One paragraph decoding the orderable part number, naming the fitted variant and package.>

## Usage
## Absolute maximum ratings
## Pins
```

### Usage

- One or two sentences saying what the part does, cited.
- `Key features:` a cited bullet list of the facts a designer selects the part on: supply
  range, current or drive strength, accuracy, interface, protection, shutdown.
- `Supply:` the recommended operating range and the typical quiescent or shutdown current,
  cited.
- `Typical application:` the external components the datasheet requires or recommends, with
  their values or value ranges, cited. Link the application circuit crop in `figures/` as
  `![Application circuit](figures/p12_application_circuit.png)`.
- Any trap the datasheet calls out, such as a pin that must be tied, a supply sequencing
  order, or a package variant with a different pinout.

### Absolute maximum ratings

- `Conditions:` one line giving the temperature range and the test conditions the table
  assumes, cited.
- A table `| Symbol | Parameter | Min | Max | Unit | Source |` holding every row of the
  datasheet's absolute maximum table, including storage temperature, junction temperature and
  each supply, input and output limit.
- ESD ratings as a cited line or a small table, when the datasheet separates them.
- One line stating what the table means: these are limits, not operating points.

### Pins

- `Pinout: [Figure x, p. N](...)` and one sentence on how the pin numbers run around the
  package.
- A table `| Pin | Name | Type | Description | Source |`, one row per pin in pin order,
  including the exposed pad and no-connect pins. The first header cell must be `Pin`.
- `Type` is the datasheet's own term, for example power, input, output, I/O, analogue,
  passive or no connect, not the KiCad electrical type.
- Call out any pin that must not float, must be tied high or low, or needs an external
  component.

## Rules

- **Never infer a value.** If a reviewer needs something the datasheet does not give, write
  `Not stated in the datasheet.` If you derive a value, state the derivation in the same
  cell.
- **The fitted variant only.** The summary covers the variant in the part number.
- **A general part, not a board review.** Write "VCC stays within 1.65 V to 5.5 V", not
  "U7 VCC on the 3V3 net". Name no board, designator, net or application.
- **Copy values exactly.** Keep the printed number. In tables the `Min`, `Typ`, `Nom`, `Max`
  and `Value` cells hold the number only and `Unit` holds the unit only. Leave a cell empty
  when the datasheet gives no value. Expressions such as `VCC + 0.3` are fine.
- **Units.** Use SI symbols with Unicode: `µA`, `°C`, `Ω`, `kΩ`, `±`, `°C/W`. Put a space
  between number and unit.
- **House style.** Australian English. Short sentences, one fact each. No semicolons and no
  em dashes. No marketing adjectives. State a datasheet inconsistency plainly and cite both
  places.
