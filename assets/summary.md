# <C> summary

Source: "<datasheet title>", <manufacturer>, document <number>, <revision and date> ([p. 1](<C>.pdf#page=1)).

<Decode the orderable part number here. Name the fitted variant and package this summary
covers. Cite the ordering information.>

## 1. Overview

<One sentence saying what the part is. Cite the page.>

| Item | Value | Source |
|---|---|---|
| Package (this part) | <package code and pin count> | ([p. N](<C>.pdf#page=N)) |
| Body | <D x E mm, pitch> | ([p. N](<C>.pdf#page=N)) |
| Device marking | <marking> | ([p. N](<C>.pdf#page=N)) |
| Orderable | <orderable part number or reel> | ([p. N](<C>.pdf#page=N)) |
| Temperature range | <min to max> | ([p. N](<C>.pdf#page=N)) |
| Lead finish and MSL | <finish, MSL> | ([p. N](<C>.pdf#page=N)) |
| Exposed thermal pad | <size or none> | ([p. N](<C>.pdf#page=N)) |

Key features:

- <feature and value> ([p. N](<C>.pdf#page=N))
- <feature and value> ([p. N](<C>.pdf#page=N))

Pinout: [Figure <x>, p. <N>](<C>.pdf#page=N). <How the pin numbers run around the package.>

| Pin | Name | Type | Description | Source |
|---|---|---|---|---|
| 1 | <name> | <power, input, output, IO, passive> | <function> | ([p. N](<C>.pdf#page=N)) |

## 2. Electrical characteristics

Conditions: <temperature range and test conditions> ([§x, p. N](<C>.pdf#page=N)).

Absolute maximum ratings ([§x, p. N](<C>.pdf#page=N)):

| Symbol | Parameter | Min | Max | Unit | Source |
|---|---|---|---|---|---|
| <symbol> | <parameter> | <min> | <max> | <unit> | ([p. N](<C>.pdf#page=N)) |

ESD ratings: <HBM and CDM> ([§x, p. N](<C>.pdf#page=N)).

Recommended operating conditions ([§x, p. N](<C>.pdf#page=N)):

| Symbol | Parameter | Min | Nom | Max | Unit | Source |
|---|---|---|---|---|---|---|
| <symbol> | <parameter> | <min> | <nom> | <max> | <unit> | ([p. N](<C>.pdf#page=N)) |

Electrical characteristics ([§x, p. N](<C>.pdf#page=N)):

| Parameter | Symbol | Test conditions | Min | Typ | Max | Unit | Source |
|---|---|---|---|---|---|---|---|
| <parameter> | <symbol> | <conditions> | <min> | <typ> | <max> | <unit> | ([p. N](<C>.pdf#page=N)) |

Thermal resistance: <junction-to-ambient, junction-to-case and the board assumed>
([§x, p. N](<C>.pdf#page=N)).

## 3. Communications interface and register map

<If the part has no bus, write `No communications interface.` and delete the rest of this
section.>

| Item | Value | Source |
|---|---|---|
| Bus type | <I2C, SPI, I2S, UART, CAN> | ([§x, p. N](<C>.pdf#page=N)) |
| Address | <address and how it is set> | ([§x, p. N](<C>.pdf#page=N)) |
| Speed | <fastest supported mode> | ([§x, p. N](<C>.pdf#page=N)) |
| IO voltage | <range> | ([§x, p. N](<C>.pdf#page=N)) |
| Pullups | <value or range> | ([§x, p. N](<C>.pdf#page=N)) |
| Clock stretching | <supported or not> | ([§x, p. N](<C>.pdf#page=N)) |
| Multi-byte access | <supported or not> | ([§x, p. N](<C>.pdf#page=N)) |

Timing at <mode> ([Table <x>, p. <N>](<C>.pdf#page=N)):

| Parameter | Symbol | Min | Typ | Max | Unit | Source |
|---|---|---|---|---|---|---|
| <parameter> | <symbol> | <min> | <typ> | <max> | <unit> | ([p. N](<C>.pdf#page=N)) |

Register map ([Table <x>, p. <N>](<C>.pdf#page=N)):

| Addr | Name | Reset | Highlights | Source |
|---|---|---|---|---|
| <addr> | <name> | <reset> | <fields a driver sets> | ([p. N](<C>.pdf#page=N)) |

Address conflict rule: every device on a shared bus must have a different address
([§x, p. N](<C>.pdf#page=N)).

## 4. Review checklist

| Check | Source |
|---|---|
| <A limit the design must not exceed> | ([§x, p. N](<C>.pdf#page=N)) |
| <A pin that must not float or must be tied> | ([§x, p. N](<C>.pdf#page=N)) |
| <A required external component and its range> | ([§x, p. N](<C>.pdf#page=N)) |
| <A supply, enable or reset order> | ([§x, p. N](<C>.pdf#page=N)) |
| <An address or bus conflict rule> | ([§x, p. N](<C>.pdf#page=N)) |
| <A register write required before enabling an output> | ([§x, p. N](<C>.pdf#page=N)) |
| <A thermal or layout constraint> | ([§x, p. N](<C>.pdf#page=N)) |

## 5. Datasheet gaps and inconsistencies

<Delete this section when there are none.>

- <Inconsistency or missing value, with both pages cited.> ([p. N](<C>.pdf#page=N))
