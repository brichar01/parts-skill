# Footprint grammar

Status: proposal, no implementation yet. Companion to
`../../../workspaces/kicad-mcp/candidate-endpoints/geometry-measurement-plan.md` (below,
*the plan*).

## 1. Purpose

parts-mcp today produces one output per part, `parts/<C>/summary.md`, written for a human and cited
page by page. The next consumer needs the same evidence in a form it can instantiate: a KiCad
footprint. This document defines the file that consumer reads, `parts/<C>/footprint.yaml`, and the
artifacts derived from it.

The grammar has one job beyond describing geometry: it must make the plan's two validation
questions answerable *without trusting whoever wrote the footprint*.

1. Can every dimension printed on the datasheet be re-derived from the footprint geometry?
2. Does the footprint comply with the house footprint standards?

The plan answers these with a measurement layer (`measure_features`) and a validation layer
(`validate_footprint_dimensions`, `lint_footprint_standards`) driven by a dimension spec and a
ruleset. What the plan does not define is where the spec comes from. It says so itself:

> A spec written by measuring the footprint always passes; the tool cannot detect that, so the
> process contract is that the spec records where each value came from.

This grammar turns that informal contract into a structural one. A dimension is declared once, with
its datasheet value, its page, its tolerance and an observation expression over the plan's own
feature vocabulary. Geometry is then *generated* from those dimensions. The two are separate
artifacts, produced by separate code, so a footprint that disagrees with its datasheet fails its own
build instead of quietly redefining the answer.

## 2. Where it sits in the pipeline

| Stage | Input | Output | Owner |
|---|---|---|---|
| Extract | PDF | `text_extraction.md`, `figures/` | existing tools |
| Summarise | extraction, figures | `summary.md` | existing brief |
| **Characterise** | extraction, figures, summary | **`footprint.yaml`** | **new brief** |
| **Generate** | `footprint.yaml`, house rules | `footprint.kicad_mod`, `footprint.items.json`, `dimension-spec.json` | **consumer** |
| **Validate** | item list, spec, ruleset | `footprint-report.md` | **kicad-minimal-mcp** (plan) |

`summary.md` and `footprint.yaml` are siblings from the same reading pass. The summary keeps the
prose a reviewer needs. The grammar keeps the numbers a machine needs, each with the citation the
summary would otherwise have carried. Section 12 check 10 makes the two agree mechanically, so
neither can drift.

The grammar is the contract. The generator may live in this repo or elsewhere, and the geometry
engine stays in one place, `kicad-minimal-mcp`'s `geometry/` package, so GEOS behaviour cannot
differ between the pre-write and post-write checks.

## 3. Requirements distilled from the plan

These are the plan's constraints that shape the syntax, not implementation advice.

| # | Requirement | Grammar consequence |
|---|---|---|
| R1 | The spec records where each value came from (`source`) | Every dimension carries `source`, `class`, `tol`; there is no unnamed numeric length anywhere in the file |
| R2 | Validation expressions use the same language as `measure_features` | `observe` uses the plan's selectors (`pad:1`, `pads.all`, `graphics.F_CrtYd`, `body`) and functions (`pitch`, `gap`, `span`) verbatim |
| R3 | Every result echoes datum and feature identities | `datum` is mandatory; observations resolve to features, never to literals |
| R4 | A rule that cannot evaluate is `skip`, never `pass` | `exceptions` is a first-class block that renders as `skip` with a reason and a citation |
| R5 | Bounding boxes are a prefilter, never a final answer | `extent` is typed to axis-aligned feature classes only; `bbox_gap` is not exposed to `observe` |
| R6 | Value classes and tolerance tiers exist | `class: nominal\|min\|typ\|max\|ref`, per-entry `tol`, tier defaults in house rules |
| R7 | Footprint-item coordinates are already footprint-local | `datum.footprint_origin` names the local origin; absolute board coordinates are inexpressible |
| R8 | Curve segmentation is the only approximation, and is reported | Arcs are emitted with an explicit `sagitta` budget (`const.sagitta`), and the report budgets it |
| R9 | Report output is deterministic | Fixed key order, 6-decimal rounding, stable UUIDs, pinned generator versions |
| R10 | The standards ruleset is ours, not KiCad's | One shared `house/footprint-rules.yaml`; a part may deviate only with a justified `deviation` |

The plan's own false-positive list is treated as a set of syntax rules, not documentation: see the
guardrails in sections 4 and 7.

## 4. Design invariants

I1. **No bare numbers in geometry.** Every length in `geometry:` is `dim.*` (a datasheet value) or
`const.*` (a house value from the ruleset). A literal number there is a schema error. This is what
stops a generated footprint from silently redefining `e` as `0.52`.

I2. **`min` and `max` class dimensions cannot be construction inputs.** A maximum height cannot
place a pad. Using one in `geometry:` is an error with the suggested remedy: declare a nominal in
`intermediates` and let the extreme appear as an `observe` bound or a ruleset assertion.

I3. **Observations run on emitted geometry, not on the ideal model.** After rounding to the KiCad
grid and, ideally, after the KiCad round trip. Quantisation error is added to the tolerance budget,
so a dimension that only just passes is attributable.

I4. **The generator may not read `observe`; the validator may not read generator bindings.** The two
are separate files consumed by separate programs, which is the structural version of the plan's
"process contract".

I5. **Every dimension is observed exactly once, or excepted once.** `check_footprint.py` fails on an
unobserved dimension, a duplicate observation, and an exception without a reason.

I6. **Templates are versioned and pinned.** `package.generator: quad@1`. A template upgrade is an
explicit edit, so a library-wide regeneration shows up as a reviewable geometry diff.

## 5. Document shape

YAML, because provenance needs comments and the kicad-mcp plan already expresses rulesets in YAML.
The file is the source; `.kicad_mod` is a target. A footprint file cannot be the source: it has
coordinates but no tolerance, no value class, no page, and no way to tell a transcribed `0.5` from a
measured one.

```yaml
schema: footprint/1

part:
  code: MCP2221AT-I_ST
  name: TI-QFN16_N                   # house naming, section 9; N provisional until Table 1 exists
  description: "QFN-16, 16 pins, TI QFN16, manufacturer land pattern"
  variant: QFN                       # the fitted package when the datasheet covers several

source:
  datasheet: MCP2221AT-I_ST.pdf
  document: DS20005505B
  revision: "2021-06-17"
  pages: {package: 21, land: 24}

package:
  family: quad                       # quad|dual|chip|sot|power|grid|axial|header|custom
  generator: quad@1
  pins: 16
  pad1: sw                           # sw|se|nw|ne|w|e, relative to the body
  numbering: ccw                     # ccw|row_major
  # rows: [[1, 2], [3]]              # required when numbering: row_major
  stagger: false                     # true when a row is inset by half a pitch
  aliases: {EP: 17}                  # symbolic pad names, resolved to numbers
  polarity: {cathode: 1}             # only for polarized two-terminal parts

land:
  mode: datasheet                    # datasheet|ipc
  density: B                         # only read when mode: ipc
  grid: 0.05                         # land-pattern dimension grid, when the datasheet uses one

datum:
  footprint_origin: pad.1.center     # house rule, overridable by deviation
  dimension_datum: body.center       # what the drawing's dimensions refer to
  zero_orientation: IPC-7351B        # house rule
  rotation: 0

format:
  quantum: 0.001                     # generator grid in mm; quantisation error joins the budget

dimensions:                           # section 6
intermediates:                        # named subexpressions, optional
geometry:                             # section 8
annotations:                          # reference/value text, from the house rules
over_determined:                      # section 9, redundancy checks
exceptions:                           # section 9, declared skips
deviations:                           # section 9, house-rule overrides
```

`intermediates` holds named expressions that several nodes or generator parameters share, for
example `body_diagonal: sqrt(dim.D^2 + dim.E^2)`. They must be acyclic and they may not read
`geometry` or `observe`, so they cannot become a back door for a measured value to re-enter
construction.

## 6. Dimensions

One node per value the datasheet prints that a footprint can express, plus the land-pattern values
the datasheet recommends. The node is the plan's spec entry with the geometry binding attached.

```yaml
dimensions:
  D:
    value: 3.00
    tol: 0.10
    class: nominal
    quantity: length                  # length|angle|count|area (mm, degrees, integer, mm²)
    scope: component                  # component|land|courtyard|silk|fab
    datum: body.center                # the datum the printed value refers to
    source: "p.21 Fig.3-1 'D'"
    observe: extent(body, y)          # a plan expression, evaluated on emitted geometry
  A1:
    value: 0.05
    tol: 0.05
    class: max
    quantity: length
    scope: component
    source: "p.21 Fig.3-1 'A1', max"
  A3:
    value: 0.20
    tol: 0.05
    class: ref
    quantity: length
    scope: component
    source: "p.21 Fig.3-1 'A3'"
```

| Key | Required | Meaning |
|---|---|---|
| `value` | yes | The number as printed, in `quantity` units |
| `tol` | yes for lengths | Absolute tolerance, or a tier name in house rules |
| `class` | yes | `nominal`, `min`, `typ`, `max`, `ref`. Only the first two are usable in `geometry:`; `ref` is a drawing reference value and is observed but not enforced tightly |
| `kind` | no | `direct` (default: read off the drawing) or `derived` (calculated from other printed dimensions). Carried into the plan's spec and its report |
| `quantity` | yes | Determines units and the comparison rule (`count` compares exactly) |
| `scope` | yes | Separates component dimensions from land, courtyard, silk and fab dimensions. The two answer different questions: a component value is re-derived from drawing geometry, a land value from the recommended pattern or from IPC |
| `datum` | when not body centre | Defaults to `datum.dimension_datum`. The plan notes datum errors masquerade as transcription errors; making it per-node makes the mistake visible |
| `source` | yes | Page, figure or table, using the summary's citation convention |
| `observe` | unless excepted | A plan expression. Omitted only when an `exception` says why |
| `bounds` | optional | `{min: dim.x_min}` or `{max: dim.x_max}` for asymmetric tolerances. Expands into two spec entries |
| `affects` | test only | Ids of other entries that may move when this value is perturbed. Used by the mutation test, defaults to just this node |

Two authoring rules, both checked:

- A dimension that is a land-pattern recommendation gets `scope: land` and a `source:` pointing at
  the recommended pattern, not the component drawing. Mixing them is the most common way a footprint
  ends up too small.
- `value` must appear on the page it cites. `check_footprint.py` reuses `check_summary.py`'s number
  matcher for this, so a drawing-only value stays a warning, exactly as in the summary.

What an observation can and cannot prove: for a land dimension that is also a construction input,
the observation is a transcription check, not an independent derivation. If the author mistypes `Z`,
the geometry and the observation move together. The independent evidence is elsewhere, and the
report should not pretend otherwise: the page-citation check proves the number is on the datasheet,
an `over_determined` entry relates it to a different dimension, and the mutation test proves the
observation is not merely echoing a cached value. Component dimensions that are *not* construction
inputs, such as `b` and `L` under `land.mode: ipc`, are genuinely independent, which is one reason
the IPC route is worth offering even when a vendor pattern exists.

## 7. Expressions

The observation language is the plan's, extended only where package topology forces it. It is one
language, one evaluator, shared with `validate_footprint_dimensions`.

```ebnf
expr      = term { ("+" | "-") term } ;
term      = factor { ("*" | "/" | "mod") factor } ;
factor    = "-" factor | primary ;
primary   = number | reference | call | "(" expr ")" | feature ;

reference = ("dim" | "const" | "arg") "." ident ;
feature   = "pad:" padref { "." attr }
          | padset { "." attr }
          | "graphics." layer { "." attr }
          | "text:" ("reference" | "value" | "user(" ident ")")
          | "body3d.lead." padref { "." attr } | "body3d.leads"
          | "body3d.terminal." padref { "." attr } | "body3d.terminals"
          | "body3d." ("body" | "pads")
          | "silk." ident
          | ("body" | "courtyard" | "fab" | "models.all") { "." attr } ;
padset    = "pads.all" | "pads.thermal" | "pads.arg(" ident ")" { setop } ;
setop     = ".side(" side ")" | ".sorted(" axis ")" | ".nth(" number ")"
          | ".excluding(" padref ")" | ".limit(" number ")" ;
attr      = "center" | "size" | "size.width" | "size.height" | "size.min_axis"
          | "drill" | "drill.diameter" | "shape" | "layer" | "area" | "union"
          | "count" | "cu[" layer "]" | "bbox" | "root" | "tip" ;
call      = fn "(" [ expr { "," expr } ] ")" ;
side      = "n" | "e" | "s" | "w" ;
axis      = "x" | "y" ;
padref    = number | ident ;       (* ident resolves through package.aliases *)
```

Namespaces are mandatory. `dim.e` is a datasheet value, `const.courtyard_margin` is a house value,
`arg.*` is a generator parameter. A bare identifier is an error, so a typo cannot resolve to
something plausible. A selector without `.center`, `.size` or another scalar attribute denotes the
union of its items, so `contains(courtyard, pads.all)` needs no explicit union call. A `source:` is
either a page citation, `house` for a rule-derived value, or `derived: <one line of arithmetic>`.
Named sub-features declared in `geometry` are addressable by path, for example `body3d.lead.1`,
`body3d.leads`, `body3d.terminal.1` or `silk.pin1_marker`, which is how a component dimension can be
observed from a drawing item the footprint emits for exactly that purpose. `body3d.leads` and
`body3d.terminals` are the unions, so `outer_span(body3d.leads, y)` gives the overall lead span.
`body3d.lead.<n>.root` is where the lead meets the body and `.tip` is its outer end, which is how a
row spacing is measured without relying on a silhouette centroid. The 3D body includes the leads and
pads; the named `body3d.lead.<n>` is the lead shape only and `body3d.pads` the pads, so a lead
measurement is not widened by its pad. The assembly and silk do not include either.

### 7.1 Function set

The first block exists in the plan. The second block is the extension this grammar needs; each
addition is a reduction to plan primitives, not a new measurement command.

| Function | Signature | Plan mapping |
|---|---|---|
| `pitch(a, b)` | features → length | `measure_features(kind="pitch")` |
| `center_distance(a, b)` | features → length | `kind="center"` |
| `min_distance(a, b)` | features → length | `kind="min"` |
| `delta(a, b, axis)` | features → length | `kind="x"` / `"y"` |
| `angle(a, b)` | features → degrees | `kind="angle"` |
| `gap(a, b)` | features → length | `kind="min"` with an `intersects` assertion (edge gap, 0 when touching) |
| `contains(container, target)` | features → bool | shapely `covers` |
| `intersects(a, b)` | features → bool | shapely `intersects` |
| `closed(feature)` | feature → bool | ring closure of the union |
| `inside(feature, layer)` | feature, layer → bool | item layer field |

| Function | Signature | Reduction |
|---|---|---|
| `span(set, axis)` | feature set, axis → length | `max(center[axis]) - min(center[axis])` over the set. This is a centre span, so it never overstates rotated pads |
| `outer_span(set, axis)` | pad set, axis → length | `max(center + size/2) - min(center - size/2)` using declared centre, size and rotation. Exact for orthogonal pads, and the supported way to measure overall land span |
| `extent(feature, axis)` | **axis-aligned** feature → length | bounding box on one axis, allowed only for `body`, `courtyard`, `fab` and rectangles; rejected for pads and silk |
| `side(set, s)` / `sorted(set, axis)` / `nth(set, i)` | grouping | pure selection over `pads.all`; resolves to `pad:<n>` before measurement |
| `annular_ring(pad)` | pad → length | `(pad.size.min_axis - pad.drill.diameter) / 2` || `numbers_contiguous(set)` | set → bool | plan's structural rule |
| `near(a, b, tol)` | features, length → bool | centre distance ≤ tol |
| `forall(set, pred)` / `exists(set, pred)` | set, predicate → bool | ruleset quantifiers |
| `max`, `min`, `abs`, `sqrt`, `sum`, `count` | numbers/sets | local reduction |

`span` versus `outer_span` versus `extent` is deliberate. The plan's example
`max(span(pads.all, x), span(pads.all, y))` for `D` conflates body length with land span. Separate
selectors and separate functions keep `D` (body) and `Z` (overall land span) from being validated
against each other's geometry, and keep an axis-aligned box from ever answering a pad dimension.

`pad.size.width` and `pad.size.height` are the **local** size before rotation. A 0.6 x 0.24 QFN pad
reports those values on all four sides, so an observation does not need to know which way the pad
was rotated. `pad.size.min_axis` and `max_axis` are the rotation-independent fallbacks.

### 7.2 Type rules

The evaluator rejects, before any geometry runs:

- `extent` on `pad:*` or `graphics.*` (bbox risk, R5); use `outer_span` on pads
- `pitch` or `min_distance` on a set rather than two features (use a quantifier)
- `span` with an empty set, which would otherwise read as 0
- an `nth` index past the end of a set
- arithmetic mixing `count` with `length`
- a comparison whose operands have different `quantity`

## 8. Generators

A generator is a named, versioned template that binds plan features to datasheet dimensions. It is
the constructive dual of the observation language: `observe` goes from geometry back to a dimension,
the generator goes from a dimension to geometry.

| Family | Covers | Required parameters |
|---|---|---|
| `chip@1` | 2-terminal passives, SOD, SMA/SMB/SMC, LED | pitch, pad size, body size |
| `dual@1` | SOIC, TSSOP, SSOP, MSOP, SOJ | pins, pitch, row span, pad size, body |
| `quad@1` | QFN, DFN, LQFP, TQFP | pins, pitch, body D/E, pad size, pad offset |
| `sot@1` | SOT-23, SOT-223, SOT-363, SOD-323 | pins, pitch, pad sizes, tab |
| `power@1` | TO-252, TO-263, TO-220 | pins, pitch, tab size and position |
| `grid@1` | BGA, LGA, WLCSP | rows, columns, pitch, ball size, depopulation |
| `axial@1` / `radial@1` | through-hole | lead spacing, drill, annular ring |
| `header@1` | pin headers, sockets | pins, pitch, row count |
| `custom@1` | explicit pad list | every pad, and a reason |

The generator owns the parts that must not vary between parts: courtyard derivation, silk and
assembly outlines, reference/value placement, mask and paste expansion, UUID derivation, rounding.
The part file supplies only what the datasheet supplies. The house generator rules live in
`house/footprint-rules.yaml`: the silk and assembly outlines use maximum package dimensions, the
courtyard is 0.25 mm beyond the body and pads, mask expansion defaults to the board rule, and the
centre cross and pin-1 dot are drawn at the house sizes. The assembly is the body-only outline at
maximum package dimensions. The 3D body is the full component silhouette and includes the leads and
pads, so its projection is what makes `b`, `e`, `HE`, `D`, `S` and the LED `terminal` observable.
The courtyard is 0.25 mm beyond the **3D body union**, not a simple offset of the maximum body
dimensions, so it follows the leads and pads rather than the body alone. The block below assumes
`land.mode: datasheet`, so the pad dimensions are land nodes. Two optional parameters now appear in
the examples: `stagger: true` for a two-pad row set between a three-pad row (SOT-23-5, TSOP-5), and
`outer_edge` for a QFN land pattern dimensioned by its overall span rather than by a body offset.

```yaml
geometry:
  pads:
    gen: quad
    pitch: dim.e
    size: {width: dim.land_w, height: dim.land_l}
    anchor: {x: dim.D / 2, y: dim.E / 2}   # lead centre from body centre
    offset: {x: dim.b / 2, y: dim.L / 2}
    shape: roundrect
    roundrect_ratio: const.roundrect_ratio
    mask: {mode: rule, dam_min: const.mask_dam_min}
    paste_ratio: const.paste_ratio
    override:
      pad:1: {shape: rect}                 # pin-1 marker, IPC style
    thermal:
      number: EP
      size: {width: dim.E2, height: dim.D2}
      paste: {mode: grid, cells: [3, 3], ratio: const.thermal_paste_ratio}
      vias: {mode: house}

  body:
    rect: {width: dim.D, height: dim.E}
    anchor: body.center

  courtyard:
    gen: body3d_union
    margin: const.courtyard_margin        # 0.25 mm beyond the 3D body and pads
    line_width: const.courtyard_line_width

  center:
    gen: cross                            # component centre marks
    length: const.center_marker_length
    line_width: const.center_marker_width
    layer: const.center_marker_layer

  silk:
    gen: body_outline
    basis: maximum                        # maximum package dimensions
    line_width: const.silk_line_width
    alignment: inner_edge_on_assembly_centre
    trim: pads                            # clip where the outline would cross a pad
    clearance: const.silk_to_pad
    pin1: dot                             # 0.5 mm, 1.0 mm for connectors

  body3d:
    gen: component
    include: [body, leads, terminals, pads]
    layer: const.body3d_layer

  fab:
    gen: body_outline
    basis: maximum
    line_width: const.assembly_line_width
    exclude: leads
    pin1: dot

  three_d:
    model: "${C}.step"
    scale: 1
    offset: {x: 0, y: 0, z: 0}

annotations:
  reference: {layer: F_Fab, height: const.designator_height, font: const.designator_font, justify: center}
```

Generator parameters are `dim.*`, `const.*`, `arg.*` or arithmetic over them. A literal length is a
schema error (I1). The only literals allowed outside expressions are the declared grids, `land.grid`
and `format.quantum`, which describe the authoring resolution rather than a geometry value.

### 8.1 Land patterns

Pads come from one of two places, and the grammar makes the author choose:

```yaml
land:
  mode: datasheet        # the datasheet prints a recommended pattern
  # or
  mode: ipc              # derive from lead dimensions at a density level
  density: B
```

In `datasheet` mode, pad dimensions are `scope: land` nodes cited to the recommended-pattern page.
The vendor's pad no longer encodes the lead: a pad that is wider than the lead means `b` cannot be
inverted, and `L` is only recoverable if the pattern happens to use our toe and heel. So the two
component dimensions take one of three routes, in this order of preference:

1. Put the lead in the 3D body (`body3d.lead.<n>`, included in `body3d`). Then `b`, `e` and `HE`
   are observed from the 3D body projection. The foot lengths `L`, `L1` and `K` remain 3D: they are
   side-view or developed lengths, and a top-view silhouette only gives `(HE - e) / 2`.
2. Relate land and lead with the datasheet's own allowances, as an `over_determined` entry, and
   observe `b` as `pad:1.size.width - 2 * dim.land_side`, where `land_side` is printed or derived.
3. Declare an `exception` of kind `land-only` or `3d-only`. The dimension is real, the drawing
   prints it, and neither the land nor the top-view 3D body carries it. That is a skip, not a pass.

In `ipc` mode the generator computes toe, heel and side from `const.ipc`, so `b` and `L` invert
directly (`pad:1.size.height - const.ipc.toe - const.ipc.heel`) and the report marks every derived
land value as `value_source: ipc` with the formula it used. Both modes record which source won, so a
reviewer can see that a part uses the vendor's pattern rather than ours.

This is the grammar's answer to "can every printed dimension be re-derived?". Some cannot, and the
file has to say which and why. A grammar that let them pass silently would produce the footprint
equivalent of a summary whose land-pattern row is invented.

## 9. Redundancy checks, exceptions, deviations

`over_determined` holds the plan's redundancy entries: relations that are over-determined by the
drawing and must stay consistent.

```yaml
over_determined:
  - id: pitch_equals_width_plus_gap
    value: 0.0
    tol: 0.02
    expr: pitch(pad:1, pad:2) - (pad:1.size.width + gap(pad:1, pad:2))
    source: "derived: e = land_w + gap, p.21 Fig.3-1"
  - id: courtyard_encloses_land
    expr: contains(courtyard, pads.all)
    source: house
```

`exceptions` is where a dimension cannot be expressed, and it is the only route to `skip`:

```yaml
exceptions:
  A3:
    reason: lead thickness before bend, not present in 2D geometry
    kind: 3d-only
    source: "p.21 Fig.3-1 'A3'"
  marking:
    reason: top marking is a 3D body feature
    kind: not-representable-in-2d
    source: "p.1 marking diagram"
  pad_corner_r:
    reason: pad corner radius is printed but absent from the item serialization
    kind: not-in-item-model
    source: "p.91 '(R0.05) TYP'"
```

`kind` is one of `3d-only`, `land-only`, `not-representable-in-2d` or `not-in-item-model`. The last
one is for a value that is in the drawing and in 2D, but that `GetItems` does not return, such as a
pad corner radius or a solder-mask expansion.

`deviations` overrides a house rule for one part, and needs a reason and a citation:

```yaml
deviations:
  - rule: silk_to_pad
    value: 0.10
    reason: 0.4 mm pitch, datasheet silk overshoots the standard margin
    source: "p.24 land pattern"
```

Every deviation renders in the report as `pass-with-deviation`, never as a plain pass, so the report
cannot be read as a clean result when the part bends the standard.

House constants live in `house/footprint-rules.yaml`. Each has a `value`, `class`, `basis`, `source`
and `status`, and the file carries a version and an overall status of its own. `check_footprint.py`
resolves every `const.*` against it and refuses a part that uses an `unverified` constant, so a
placeholder cannot quietly become a library standard. A `provisional` constant passes with a
warning, which is the right tier for a working DRC clearance or a paste fraction that the house
guidelines do not define.

The file is now merged with the personal hardware guidelines,
`~/personal/Personal/electronics/Footprints.md`, and is at version 1, `status: partial`. The layer,
land, mask and naming rules are cited there: maximum-dimension assembly and silk outlines, 0.25 mm
courtyard excess, 0.05 mm courtyard line, 0.2 mm silk line, 0.1 mm assembly line, 0.5 mm pin-1 dot,
1 mm centre cross, 100 µm minimum mask dam, 70 µm minimum mask expansion, IPC-7351B zero
orientation, and the two footprint name formats. What remains unverified is listed in the file: the
silk-to-pad clearance (a DRC setting, not a house dimension), paste fractions, and the IPC
toe/heel/side values. Appendix B (manufacturer codes) and Table 1 (pattern variants) are referenced
by the guidelines but are not in the vault, so the `_N` pattern variant in the examples is
provisional.

Two values still need care because they are not KiCad fields: mask expansion is 0.0 in KiCad by
default, so the grammar expresses the house policy as `mask: {mode: rule}` rather than a number, and
KiCad stores paste as a shrink ratio where 0.0 means no shrink, so `paste_ratio: 1.0` is a different
unit and needs conversion in the generator.

## 10. Emitted artifacts

Three files, all deterministic:

| File | Consumer | Contents |
|---|---|---|
| `footprint.kicad_mod` | KiCad library, git review | The footprint, canonical formatting, stable `tstamp` values derived from `hash(part, feature)` |
| `footprint.items.json` | `write_footprint_items` in kicad-minimal-mcp | The same items in the write path's mm JSON vocabulary, so no `.kicad_mod` parser is needed |
| `dimension-spec.json` | `validate_footprint_dimensions` | The plan's spec format verbatim: `entries` from `dimensions` plus `over_determined` |

`dimension-spec.json` is generated, so it must not be edited by hand. It is the file the validator
reads, and it is the file the report cites by `source`.

Rounding: `format.quantum` (0.001 mm) is the generator's grid. The report records the maximum
quantisation error and adds it to each entry's tolerance budget, so a pass is never an artefact of
rounding.

## 11. Validation flow

```text
footprint.yaml
  │  check_footprint.py        structural, offline: schema, namespaces, coverage, citations
  ▼
generator                       emits .kicad_mod + items.json + dimension-spec.json
  │  preflight                 closed-form rect/annulus checks, no shapely (pads are known rects)
  ▼
kicad-minimal-mcp               write items, commit, re-read
  │  validate_footprint_dimensions(spec)
  │  lint_footprint_standards(house/footprint-rules.yaml)
  ▼
footprint-report.md             per-entry expected/measured/residual/tol/status/source,
                                per-rule pass/fail/skip with evidence, deviations, exceptions
```

Two properties matter here.

First, measurement happens on the footprint KiCad actually stored, not on the generator's intent.
That catches writer bugs and rounding, which are invisible to a self-check.

Second, the structural check runs before geometry exists. It needs no KiCad, no shapely and no
network, so it fits the repo's existing offline test style and can gate the characterise step on its
own.

### 11.1 Report

The plan's report columns, plus three that the grammar can supply and the plan cannot:

| Added column | Why |
|---|---|
| `scope` | Distinguishes a component dimension from a land recommendation, so a reviewer knows which drawing to check |
| `datum` | Echoed per entry, because most apparent transcription errors are datum errors |
| `value_source` | `datasheet` or `ipc`, so a derived pad never looks like a printed one |

## 12. Checks

`check_footprint.py <C>` mirrors `check_summary.py`, and fails on:

1. Schema: unknown keys, missing required keys, wrong quantity/unit for a key.
2. I1: any numeric literal inside `geometry:` that is not a `const.*` reference, other than the
   declared grids `land.grid` and `format.quantum`.
3. I2: a `min`/`max` class dimension used in `geometry:`.
4. I5: a dimension with no `observe` and no `exception`, a duplicate observation, an exception
   without `reason` or `source`.
5. Citation: every page citation resolves, and the printed value appears on that page (reusing
   `check_summary.py`'s matcher, with drawing pages downgraded to warnings). `house` and
   `derived: ...` sources are exempt from the page check but must parse.
6. Namespace: unresolved `dim.*`, `const.*`, `arg.*`, `pad:<n>` outside `package.pins` ∪ aliases.
7. Closure: every generator parameter is bound, every alias resolves, every layer name is a real
   KiCad layer and matches `scope`.
8. Type rules from section 7.2.
9. `land.mode` present, and when it is `datasheet` the pad dimensions carry `scope: land`, while
   `ipc` mode has no land nodes and derives them from `const.ipc`.
10. Summary agreement: the summary's package row, pin count and cited land-pattern page match the
    grammar. This is the mechanism that keeps the two outputs of one reading pass consistent.
11. Board shape: no `Edge.Cuts` graphics in a footprint. The board outline belongs to the board.
12. Mask: a `mask: {mode: rule}` part is a `skip` for the dam check until the board settings are
    known, never a pass. `mode: manufacturer` or `mode: manual` carries the value and is checked.

The check exits non-zero, like `check_summary.py`, and a known datasheet defect goes under
`## Known issues` in the extraction report rather than being silenced in the grammar.

### 12.1 Mutation test (integration, sampled parts)

The plan's residual risk is a spec written to match the footprint. The structural check cannot see
that, so the integration test does, on a sample of parts:

1. Take one dimension, replace `value` with `value + 10 * tol`.
2. Regenerate and validate.
3. Assert that the mutated entry's residual equals the injected delta, and that every other entry's
   change lies inside the closure declared by `affects:` on the mutated node.

A tautological observation fails this, because the perturbation would not move it. The check is
cheap to author (default `affects` is the node itself) and it is the only evidence that the
observation and the construction are independent.

## 13. Worked example

Illustrative shape and key placement. The numbers are placeholders for the sketch; the brief forbids
inventing one, and a real file cites every value.

```yaml
schema: footprint/1
part: {code: QFN16, name: QFN-16_3x3mm_P0.5mm, variant: QFN}

package:
  family: quad
  generator: quad@1
  pins: 16
  pad1: sw
  numbering: ccw
  aliases: {EP: 17}

land: {mode: datasheet, density: B}
datum: {footprint_origin: pad.1.center, dimension_datum: body.center}

dimensions:
  D:   {value: 3.00, tol: 0.10, class: nominal, quantity: length, scope: component,
         source: "p.21 Fig.3-1 'D'", observe: extent(body, y)}
  E:   {value: 3.00, tol: 0.10, class: nominal, quantity: length, scope: component,
         source: "p.21 Fig.3-1 'E'", observe: extent(body, x)}
  e:   {value: 0.50, tol: 0.05, class: nominal, quantity: length, scope: component,
         source: "p.21 Fig.3-1 'e'",
         observe: pitch(pads.side(w).sorted(y).nth(0), pads.side(w).sorted(y).nth(1))}
  b:   {value: 0.25, tol: 0.05, class: nominal, quantity: length, scope: component,
         source: "p.21 Fig.3-1 'b'"}
  L:   {value: 0.40, tol: 0.10, class: nominal, quantity: length, scope: component,
         source: "p.21 Fig.3-1 'L'"}
  land_w: {value: 0.30, tol: 0.05, class: nominal, quantity: length, scope: land,
           source: "p.24 recommended land pattern", observe: pad:1.size.width}
  land_l: {value: 0.80, tol: 0.05, class: nominal, quantity: length, scope: land,
           source: "p.24 recommended land pattern", observe: pad:1.size.height}
  Z:   {value: 3.50, tol: 0.10, class: nominal, quantity: length, scope: land,
         source: "p.24 recommended land pattern", observe: outer_span(pads.all, y)}
  D2:  {value: 1.70, tol: 0.10, class: nominal, quantity: length, scope: component,
         source: "p.21 Fig.3-1 'D2'", observe: pad:EP.size.height}
  E2:  {value: 1.70, tol: 0.10, class: nominal, quantity: length, scope: component,
         source: "p.21 Fig.3-1 'E2'", observe: pad:EP.size.width}
  A:   {value: 0.80, tol: 0.05, class: max, quantity: length, scope: component,
         source: "p.21 Fig.3-1 'A', max"}
  A1:  {value: 0.05, tol: 0.05, class: max, quantity: length, scope: component,
         source: "p.21 Fig.3-1 'A1', max"}

geometry:
  pads:
    gen: quad
    pitch: dim.e
    size: {width: dim.land_w, height: dim.land_l}
    outer_edge: dim.Z / 2
    mask: {mode: rule, dam_min: const.mask_dam_min}
    thermal: {number: EP, size: {width: dim.E2, height: dim.D2}}
  body: {rect: {width: dim.D, height: dim.E}}
  body3d: {gen: component, include: [body, pads], layer: const.body3d_layer}
  courtyard: {gen: body3d_union, margin: const.courtyard_margin, line_width: const.courtyard_line_width}
  center: {gen: cross, length: const.center_marker_length, line_width: const.center_marker_width,
           layer: const.center_marker_layer}
  silk: {gen: body_outline, basis: maximum, line_width: const.silk_line_width,
         trim: pads, pin1: dot}
  fab:
    gen: body_outline
    basis: maximum
    line_width: const.assembly_line_width
    exclude: leads
    pin1: dot
  three_d: {model: "QFN16.step"}

over_determined:
  - {id: land_w_plus_gap, value: 0.0, tol: 0.02,
     expr: pitch(pad:1, pad:2) - (pad:1.size.width + gap(pad:1, pad:2)),
     source: "derived: e = land_w + gap, p.24"}

exceptions:
  A:  {reason: body height, not present in 2D geometry, kind: 3d-only, source: "p.21 Fig.3-1 'A'"}
  A1: {reason: standoff, 3D body feature, kind: 3d-only, source: "p.21 Fig.3-1 'A1'"}
  b:  {reason: lead width, QFN leads are bottom pads and not in the top-view 3D body, kind: land-only, source: "p.21 Fig.3-1 'b'"}
  L:  {reason: lead length, QFN leads are bottom pads and not in the top-view 3D body, kind: 3d-only, source: "p.21 Fig.3-1 'L'"}
```

Reading it back: the pad dimensions are land values validated against pad geometry, the pitch is
validated by picking two pads on one side, and the body by its own outline. The QFN leads are bottom
pads, so the top-view 3D body cannot observe `b` or `L`; they stay skipped. `Z` and the pad sizes
are construction inputs, so their observations are transcription checks; the redundancy entry is
what makes them independent. Nothing in `observe` references a generator argument, so an observation
can disagree with the construction.

Report excerpt:

```text
id      scope      expected  measured  residual  tol    status  source                        value_source
e       component  0.500     0.5000    0.0000    0.050  pass    p.21 Fig.3-1 'e'              datasheet
b       component  -         -         -         -      skip    p.21 Fig.3-1 'b'  (land-only)  datasheet
L       component  -         -         -         -      skip    p.21 Fig.3-1 'L'  (3d-only)    datasheet
land_w  land       0.300     0.3000    0.0000    0.050  pass    p.24 land pattern             datasheet
Z       land       3.500     3.5000    0.0000    0.100  pass    p.24 land pattern             datasheet
A       component  -         -         -         -      skip    p.21 Fig.3-1 'A'  (3d-only)    datasheet
```

### 13.1 What the hand-written files changed

Four part files were written by hand from their datasheets before any generator exists:
`parts/BAT54CLT3G/`, `parts/LTST-C193KRKT-5A/`, `parts/MC78LC18NTRG/` and `parts/LP5569RTWR/`.
They confirmed the shape, found these gaps, and were then reconciled with the personal house rules:

| Gap | Fix carried into the grammar |
|---|---|
| `pad1` had only four corners | added `w` and `e` for two-terminal parts |
| Numbering had no vocabulary beyond `ccw` | `numbering: row_major` with `package.rows: [[1, 2, 3], [5, 4]]` |
| A polarized two-terminal part had nowhere to say which pad is the cathode | `package.polarity: {cathode: 1}` |
| The silk and fab generators could not say "trim at pads" or "no silk" | `silk.trim: pads`, `silk.clearance: const.silk_to_pad`, `silk.gen: none` |
| A 5-pin SOT/TSOP row is staggered, not a rectangle | `package.stagger: true` |
| A QFN land pattern is dimensioned by its outer span, not by a body offset | `pads.outer_edge: dim.land_span / 2` |
| Pad size can be read from a rotated side pad | `pad.size.width/height` is the local size before rotation, so a 0.6 x 0.24 QFN pad reports that on every side |
| Thermal vias are in the land pattern but absent from the plan's feature table | `thermal.vias` is generated, but `via_pitch` and `via_drill` must be declared `skip`; a `vias.all` selector is the missing piece |
| A pad corner radius is printed but not in the item serialization | carried as a dimension with `kind: not-in-item-model` |
| Some tables give min/max only, or a BSC dimension | nom is the midpoint, tol is half the range; BSC takes the drawing resolution, 0.01 |
| A lead dimension is absent from both the land and the top-view 3D body | `kind: land-only` or `3d-only` is the correct skip, not a defect |
| The house guidelines name footprints and describe them | `part.name` follows the manufacturer-specific format, `part.description` starts with package and pin count |
| The house guidelines fix the layer geometry | `basis: maximum` for silk and assembly, centre cross, 0.5 mm pin-1 dot, mask dam and expansion floors |
| The 3D body is the full component silhouette, including leads and pads | `body3d.lead.<n>`, `body3d.leads`, `body3d.terminal.<n>`; b, e, HE, D, S and terminal become observable |
| The courtyard is 0.25 beyond the 3D body union, not a body offset | `courtyard.gen: body3d_union`; the excess is measured from the widest of body, leads and pads |
| The house guidelines reject 0 mm mask expansion | `mask: {mode: rule, dam_min: const.mask_dam_min}` replaces a fixed `mask_margin` |
| Appendix B and Table 1 are missing from the vault | the `_N` pattern variant is marked provisional in the house file |

What the four files report:

| Part | Observed | Skipped | Total |
|---|---|---|---|
| BAT54CLT3G, SOT-23 | 9 | 6 | 15 |
| LTST-C193KRKT-5A, 0603 | 7 | 3 | 10 |
| MC78LC18NTRG, TSOP-5 | 10 | 5 | 15 |
| LP5569RTWR, WQFN-24 | 8 | 7 | 15 |

The 3D body is the full component silhouette. On the SOT-23 it makes `b`, `e` and `HE` observable;
`L` and `L1` remain 3D because they are side-view and developed lead lengths, and the top-view
silhouette only gives `(HE - e) / 2`. `A`, `A1`, `c` and `T` are 3D. On the 0603 LED the terminal
band is part of the 3D body, so `terminal` is observable; the height and notch are 3D. The TSOP-5
makes `D` and `S` observable, with `K` still a side-view foot length. The WQFN is unchanged because
its leads are bottom pads, so the top-view 3D body adds nothing beyond the body and pad geometry
already measured. A grammar that reported `L`, `L1` or `K` as observable from a top-view silhouette
would be inventing geometry.

## 14. Mapping to the plan

| Plan construct | Grammar construct |
|---|---|
| `entries[].value_mm` | `dimensions.<id>.value` |
| `entries[].tol_mm` | `dimensions.<id>.tol` |
| `entries[].expr` | `dimensions.<id>.observe` |
| `entries[].kind` (`direct`, `derived`, `redundancy`, `3d-only`) | `dimensions.<id>.kind`, `over_determined`, `exceptions[].kind` |
| `entries[].source` | `dimensions.<id>.source`, required |
| Feature selectors (`pad:1`, `pads.all`, `graphics.F_CrtYd`) | same, plus side/sorted/nth grouping |
| 3D body outline | `body3d.body`, `body3d.pads`, `body3d.lead.<n>`, `body3d.leads`, `body3d.terminal.<n>`; a 2D projection, not the model's z extent |
| `measure_features` kinds | `pitch`, `center_distance`, `min_distance`, `delta`, `angle`, `gap` |
| `lint_footprint_standards(ruleset)` | unchanged; the part file adds `deviations` |
| `validate_footprint_dimensions(spec)` | consumes the generated `dimension-spec.json` |
| Datum echo | `datum` plus per-node `datum` |

The plan's tools need no signature change. Three things are worth adding to it: a `scope` field on
spec entries, an accepted `observed_on: emitted|roundtrip` flag so the report can say which geometry
the measurement came from, and a `body3d` selector. `GetItems` already returns the 3D Body outline
as a graphic, but the split into body, pads, lead and terminal shapes is a semantic layer the
grammar owns. The outline is a top-view projection, so it gives in-plane widths and spans but not
the side-view foot lengths.

## 15. What to build, in order

1. `mcp/footprint.schema.json`: the schema, so the brief and the checker share one definition.
2. `tools/footprint_brief.md`: the authoring brief, structured like `summary_brief.md`. Pick a
   family, fill the dimension table, declare exceptions, never derive geometry by eye.
3. `tools/check_footprint.py`: section 12 checks 1 to 10, reusing `build_index.split_pages` and
   `check_summary`'s number matcher.
4. Two reference parts by hand, one `quad` and one `chip`, to shake out the grammar before any
   generator exists.
5. The generator and the `.kicad_mod` writer, in the consumer repo, with the item JSON as the
   transport.
6. House rules extended with the IPC toe/heel/side constants for `land.mode: ipc`.
7. `datasheets.db` gains a `dimensions` table from the grammar, so cross-part queries become
   possible ("all 0.5 mm pitch QFN parts", "parts with no footprint yet").
8. Mutation test on the two reference parts, wired into the existing fake-socket integration tests.

## 16. Open questions

1. Where does the generator live: a new consumer repo, or `mcp/` here? The grammar is the contract
   either way, but the answer decides whether the consumer can depend on a KiCad checkout.
2. Is `land.mode: datasheet` the default for every part, with `ipc` only when the datasheet prints
   no recommended pattern, or is the house default IPC-B with datasheet values as cross-checks?
3. Should `summary.md` gain a generated package table from the grammar, or stay hand-written with
   `check_footprint.py` enforcing agreement? Generated removes drift but changes the summary brief.
4. Naming: IPC-7351 style (`QFN-16_3x3mm_P0.5mm`) or vendor orderable style? The example assumes
   the former, which sorts well in a library.
5. Does the consumer need through-hole families in the first pass, or can `axial`/`radial` wait?
6. How many footprints may one part folder carry? The summary covers the fitted variant only; the
   simplest consistent rule is one footprint per part, chosen in `part.variant`.
