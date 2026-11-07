# Summary brief

You write the curated summary of ONE part from its cleaned text extraction and figures. Your prompt gives the chip code `<C>`, the renders directory `<R>`, and the fitted variant if the datasheet covers several.

The summary is what engineers and agents read first, and the index takes its parameters, pins, title and category from it. Every value in it must be traceable to a page.

Paths are relative to the collection root, the directory that holds `datasheets.db`. Run every command from there.
- Part folder: `<C>/`
- Sources: `<C>_textextraction.md` (one `## Page N` section per PDF page) and `images/` with `images/figures.tsv`. Page N in the extraction is page N of `<C>.pdf`.
- Page renders at 100 dpi: `<R>/<C>/page-NN.png`, for checking a value or reading a figure.
- Output: `<C>_summary.md` in the part folder. Write only this file.
- Navigation: `python3 -I tools/query_index.py datasheets.db section <C> "<heading>"`, `page <C> <N>`, `search "<words>" --part <C>`, `tables --part <C>`, `equations --part <C>`. Rebuild the index first if `parts --text <C>` does not list the part: `python3 -I tools/build_index.py . datasheets.db`.
- Two good examples to read before you start: `TPS55287RYQR/TPS55287RYQR_summary.md` (an IC with an interface) and `BAT54CLT3G/BAT54CLT3G_summary.md` (a discrete part).

## Rules

- **Cite everything.** Every sentence, bullet and table row carries a link to its page: `([§7.5](<C>.pdf#page=7))`, `([Table 4-1, p. 3](<C>.pdf#page=3))`, `([Figure 7-1, p. 34](<C>.pdf#page=34))`, `([Eq. 3, §6.3.8](<C>.pdf#page=19))` or `([p. 12](<C>.pdf#page=12))`. Use the datasheet's own section, table, figure or equation number in the label. Tables carry a `Source` column holding the link.
- **Never infer a value.** If the datasheet does not give something a reviewer needs (a pullup value, a land pattern, a thermal figure), write `Not stated in the datasheet.` If you derive something, say how in the same cell, for example "Units not stated. It reproduces the datasheet points with RFSW in ohms and fSW in MHz".
- **The fitted variant only.** A family datasheet covers several voltages, packages or channel counts. Give the values for the fitted part, and say in the part number paragraph which variant this is. Decode the part number from the ordering information.
- **A general overview, not a board review.** The summary says what the part needs to work safely in any design. Name no board, designator, net or application the part is used in. Use the datasheet's pin and signal names, and state each requirement as the datasheet bounds it: write "VCC stays within 1.65 V to 5.5 V", not "U7 VCC (3V3 net) stays within 1.65 V to 5.5 V".
- **Copy values exactly.** Keep every number as printed. In tables, the `Min`, `Typ`, `Nom`, `Max` and `Value` cells hold the number only, and `Unit` holds the unit only, so the index can compare values. Leave a cell empty when the datasheet gives no value. Expressions such as `VCC + 0.3` are fine.
- **Units.** Use the SI symbols with Unicode: `µA`, `°C`, `Ω`, `kΩ`, `±`, `°C/W`. Put a space between number and unit. Write equations as inline LaTeX copied from the extraction's `$$` block, for example `$V_{BAT} = 2.1\,\text{V} \times (1 + R_2/R_1)$`.
- **House style.** Australian English. Short sentences, one fact each. No semicolons and no em dashes. No marketing adjectives. State a datasheet inconsistency plainly and cite both places.

## Structure

The headings below are fixed, including their numbers. Leave out a section that does not apply, and keep the numbers of the others. A passive part has no section 6, and its section 7 is one paragraph.

```
# <C> summary

Source: "<datasheet title>", <manufacturer>, document <number>, <revision and date> ([p. 1](<C>.pdf#page=1)).

<One paragraph decoding the part number, cited to the ordering information. Name the variant this summary gives, if the datasheet covers several.>

## 1. Overview
## 2. Absolute maximum ratings and recommended operating conditions
## 3. Electrical characteristics
## 4. Pin functions
## 5. Typical application and supporting circuitry
## 6. Communications interface
## 7. Bring-up procedure
## 8. Review checklist
## 9. Datasheet inconsistencies and gaps        (only when there are some)
```

The title on the `Source:` line must be in double quotes. The index reads it.

### 1. Overview

- One sentence saying what the part is, cited.
- A table `| Item | Value | Source |` with rows `Package (this part)`, `Body` (dimensions and pitch), `Device marking`, `Orderable` or `Reel`, `Temperature range`, and `Lead finish and MSL`. Add an `Exposed thermal pad` row where there is one.
- `Key features:` then a cited bullet list of the facts a designer selects the part on: voltage and current range, accuracy, quiescent current, protection features.

### 2. Absolute maximum ratings and recommended operating conditions

- `Absolute maximum ratings ([§x](...)):` then a table `| Symbol | Parameter | Min | Max | Unit | Source |`.
- ESD ratings as one cited line.
- `Recommended operating conditions ([§x](...)):` then a table `| Symbol | Parameter | Min | Nom | Max | Unit | Source |`.
- Thermal resistances as a cited line or a small table. Name the board the figures assume.

The words "Absolute maximum" and "Recommended operating" must stay in these lead-in lines. The index sorts parameters by them.

### 3. Electrical characteristics

- `Conditions:` line giving the temperature range and test conditions the table assumes, cited.
- A table `| Parameter | Symbol | Test conditions | Min | Typ | Max | Unit | Source |`. Include every row that matters for the fitted variant: supply and quiescent currents, thresholds, accuracy, timing, logic levels, drive strength, thermal shutdown. Use one row per test condition.

### 4. Pin functions

- `Pinout: [Figure x, p. N](...).` then one sentence on how the pin numbers run around the package.
- A table `| Pin | Name | Type | Description | Source |`, one row per pin, in pin order, including the exposed pad and no-connect pins. The first header cell must be `Pin`.
- Call out any trap, such as a pinout that differs from the usual for the package.

### 5. Typical application and supporting circuitry

Use these sub-headings where the datasheet supports them:

- `### Typical application`: what the reference circuit does, cited to its figure, and a `| Item | Value | Source |` table of its component values.
- `### Required external components`: `| Component | Requirement | Source |`. Decoupling, bootstrap, compensation, pullups, sense resistors, with values or limits.
- `### Design equations`: `| Purpose | Equation | Source |`, one row per equation, cited with its equation number.
- `### Layout guidelines`: cited bullets. End with links to the layout example, land pattern and stencil pages.

### 6. Communications interface

- `| Item | Value | Source |`: bus type, address and how it is set, speeds, IO voltage, pullups, clock stretching, multi-byte access.
- A timing table at the fastest supported mode.
- `Register map` as `| Addr | Name | Reset | Highlights | Source |`, one row per register. Highlights name the fields a driver sets.

### 7. Bring-up procedure

- `| Step | Detail | Source |`: supply order and thresholds, enable, reset, configuration before enabling an output, shutdown behaviour.
- `Default state after power-up:` cited bullets.
- `First transactions that prove the part is alive:` a numbered list of reads and writes with the expected values, for a part with an interface.
- `Pitfalls the datasheet notes:` cited bullets. End with whether the datasheet lists errata.

For a passive part, write one paragraph: no sequencing, reset or registers, plus the simplest bench check the datasheet supports, such as a diode drop at a stated current.

### 8. Review checklist

A table `| Check | Source |`. Each row is one requirement the part places on any design that uses it: a limit not exceeded, a pin tied correctly, a component value inside its range, a firmware order. A reviewer confirms each row against a schematic, a layout or firmware, so state it in the datasheet's terms, for example "Each device on a shared bus has a different address". Cover every absolute maximum, every pin that must not float, and every required external component.

### 9. Datasheet inconsistencies and gaps

Only when there are some. Cited bullets: places where the datasheet contradicts itself, and things a reviewer needs that it does not state.

## Check before you finish

1. Run the checker and fix everything it reports. Never delete a printed value or invent one to silence it. An error the datasheet itself causes, such as a value printed only inside a drawing image or a part with no numbered pins, stays: add an entry for it under `## Known issues` in `<C>_extraction_report.md`, quoting the error, and count it in your reply.

   ```sh
   python3 -I tools/check_summary.py <C>
   ```

   It confirms the structure, that every citation points at a real page, that every table number appears on the page it cites, and that the index can read the parameter and pin tables.
2. Open the render of the absolute maximum ratings page and the pin table page. Confirm those values by eye.

Your final reply is ONE line: `<C>: sections S, parameters P, pins N, checklist rows K, checker OK|<n> problems`.
