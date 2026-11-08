# Summary brief

Write `parts/<C>/summary.md` from the cleaned `text_extraction.md` and the kept figures. The
summary is what an engineer reads first. Every value, bullet and table row must be traceable
to a page.

Start from `assets/summary.md`. The heading numbers are fixed. Section 3 is always present: it
holds the interface and register map for a bus part, or the one-line note
`No communications interface.` when there is none. Section 5 is optional.

## Supplementary documents

A hardware design guide, layout checklist or XLSX checklist placed next to the datasheet is a
secondary source. Read it before the summary and cite it by file and page or sheet. Use
`python3 -I tools/xlsx_dump.py <file>.xlsx` to dump the sheets.

## Citation style

Use the datasheet's own section, table, figure or equation number in the label, and link to
the PDF page:

```md
([p. 3](<C>.pdf#page=3))
([Table 4-1, p. 3](<C>.pdf#page=3))
([Figure 7-1, p. 34](<C>.pdf#page=34))
([§7.5, p. 7](<C>.pdf#page=7))
([Eq. 3, §6.3.8, p. 19](<C>.pdf#page=19))
```

Page N is PDF page N. A citation to a page that does not exist is an error. Every table row
needs a `Source` cell, unless the row says `Not stated in the datasheet.`

## Rules

- **Never infer a value.** If the datasheet does not give something a reviewer needs, write
  `Not stated in the datasheet.` If you derive a value, state the derivation in the same
  cell, for example "Derived: the datasheet gives the range and the tolerance".
- **The fitted variant only.** A family datasheet covers several voltages, packages or
  channel counts. Give the values for the fitted part and name the variant in the part-number
  paragraph.
- **A general overview, not a board review.** State requirements in the datasheet's terms.
  Name no board, designator, net or application. Write "VCC stays within 1.65 V to 5.5 V",
  not "U7 VCC on the 3V3 net".
- **Copy values exactly.** Keep the printed number. In tables the `Min`, `Typ`, `Nom`, `Max`
  and `Value` cells hold the number only, and `Unit` holds the unit only. Leave a cell empty
  when the datasheet gives no value. Expressions such as `VCC + 0.3` are fine.
- **Units.** Use SI symbols with Unicode: `µA`, `°C`, `Ω`, `kΩ`, `±`, `°C/W`. Put a space
  between number and unit. Write equations as inline LaTeX copied from the extraction's
  `$$` block.
- **House style.** Australian English. Short sentences, one fact each. No semicolons and no
  em dashes. No marketing adjectives. State a datasheet inconsistency plainly and cite both
  places.
- **No invented registers.** A part with no I2C, SPI, I2S, UART, CAN or similar interface
  gets one line under section 3: `No communications interface.` Do not add a register table.

## Structure

```md
# <C> summary

Source: "<datasheet title>", <manufacturer>, document <number>, <revision and date> ([p. 1](<C>.pdf#page=1)).

<One paragraph decoding the orderable part number, naming the fitted variant and package.>

## 1. Overview
## 2. Electrical characteristics
## 3. Communications interface and register map
## 4. Review checklist
## 5. Datasheet gaps and inconsistencies
```

### 1. Overview

- One sentence saying what the part is, cited.
- A table `| Item | Value | Source |` with rows for `Package (this part)`, `Body` (dimensions
  and pitch), `Device marking`, `Orderable` or `Reel`, `Temperature range`, `Lead finish and
  MSL`, and `Exposed thermal pad` where there is one.
- `Key features:` then a cited bullet list of the facts a designer selects the part on:
  voltage and current range, accuracy, quiescent current, protection and interface features.
- `Pinout: [Figure x, p. N](...)` and one sentence on how the pin numbers run around the
  package. Then a table `| Pin | Name | Type | Description | Source |`, one row per pin in
  pin order, including the exposed pad and no-connect pins. The first header cell must be
  `Pin`.
- Call out any trap, such as a pinout that differs from the usual for the package.

### 2. Electrical characteristics

- `Conditions:` one line giving the temperature range and test conditions the tables assume,
  cited.
- `Absolute maximum ratings ([§x](...)):` then a table
  `| Symbol | Parameter | Min | Max | Unit | Source |`.
- ESD ratings as one cited line or a small table.
- `Recommended operating conditions ([§x](...)):` then a table
  `| Symbol | Parameter | Min | Nom | Max | Unit | Source |`.
- `Electrical characteristics ([§x](...)):` then a table
  `| Parameter | Symbol | Test conditions | Min | Typ | Max | Unit | Source |`. Include the
  rows that matter for the fitted variant: supply and quiescent current, thresholds,
  accuracy, timing, logic levels, drive strength, thermal shutdown. Use one row per test
  condition.
- Thermal resistances as a cited line or a small table. Name the board the figures assume.

Keep the words `Absolute maximum` and `Recommended operating` in the lead-in lines.

### 3. Communications interface and register map

Include this section for every part. When the fitted part has a communications interface, fill
it. When it does not, write `No communications interface.` and nothing else.

- A table `| Item | Value | Source |`: bus type, address and how it is set, supported speeds,
  IO voltage, pullups, clock stretching, multi-byte access, reset behaviour.
- A timing table at the fastest supported mode.
- `Register map` as `| Addr | Name | Reset | Highlights | Source |`, one row per register.
  `Highlights` names the fields a driver sets. Add a second table
  `| Addr | Bit | Field | Reset | Description | Source |` only when the bit fields are
  needed to write a driver.
- State the address conflict rule: every device on a shared bus must have a different
  address.

### 4. Review checklist

A table `| Check | Source |`. Each row is one requirement the part places on any design that
uses it: a limit not exceeded, a pin tied correctly, a component value inside its range, a
firmware order, an address conflict. A reviewer confirms each row against a schematic, a
layout or firmware. State it in the datasheet's terms.

Cover at least:

- every absolute maximum that a design can approach
- every pin that must not float, and every pin that must be tied high or low
- every required external component and its value or range
- supply sequencing, enable and reset behaviour
- address selection and bus conflicts, when there is an interface
- register writes that must happen before an output is enabled
- thermal and layout constraints that change the part's behaviour

### 5. Datasheet gaps and inconsistencies

Include only when there are some. Cited bullets: places where the datasheet contradicts
itself, and things a reviewer needs that it does not state.

## Check before you finish

1. Count the sections and confirm the required headings. The required sections are 1
   Overview, 2 Electrical characteristics, 3 Communications interface and register map, and
   4 Review checklist. Section 5 is optional.
2. Confirm every citation points at `<C>.pdf` and at an existing page.
3. Confirm every table row has a `Source` cell with a page link, or says
   `Not stated in the datasheet.`
4. Open the render of the absolute maximum ratings page and the pin table page. Confirm the
   values by eye.
5. Read the review checklist. No script can judge whether it is complete.

## Review gate

Finish this stage by presenting Gate 4 in `SKILL.md`: each section, the citation count, every
`Not stated in the datasheet.` item and the full review checklist. Stop. Do not begin the
footprint until the user approves the summary.
