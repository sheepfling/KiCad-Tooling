# Native connector-inventory candidate regression

This synthetic pair checks source-bound connector inventory discovery from
native netlists. The fault contains eight inventory candidates:

- `U7` uses the standard `Connector_Generic:Conn_01x02` symbol library.
  Both generic passive pins are left open. Source-bound connector inventory
  retains their exact pin numbers, functions, electrical types, and empty net
  assignments; this is coverage evidence, not a claim that either pin must
  connect.
- `A7` uses a custom `Vendor:ExternalPort` symbol under an unusual reference,
  with the standard `Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical`
  footprint. Its pin 1 is a generic native `power_in` left unassigned and pin 2
  is a generic native `power_out` left unassigned.
- `A8` uses the same custom symbol under an unusual reference, with the
  standard
  `TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal`
  footprint. Its generic `power_in` pin 1 is assigned in the synthetic
  schematic as a connected control.
- `A9` uses a separate custom symbol with one open generic `input`, one open
  `bidirectional`, and one open generic `passive` pin, paired with the standard
  `Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical` footprint. The
  directional and passive contacts are separate review candidates. Pin 3
  carries an explicit schematic no-connect marker; source-bound geometry
  reports that intent as review context but does not suppress the passive-pin
  prompt.
- `BAT1`, `DS1`, `JP1`, and `U9` use standard `Battery`, `Display`, `Jumper`,
  and `Socket` footprints with the same minimal custom symbol. These four
  families are inventory-review candidates only; their footprint identities do
  not establish an external interface or activate connector pin heuristics.

The fault also contains `U8` with the `TestPoint:TestPoint_Pad_D1.0mm`
footprint. The control contains `U8` and the same four contact-family
components. Test-point footprints and custom `Connector_TestPoint*` and
`TerminalBlock_TestPoint*` aliases are excluded. The control explicitly marks
`BAT1`, `DS1`, `JP1`, and `U9` as reviewed local components (`not_applicable`),
which makes coverage `COMPLETE` while preserving the four auditable
dispositions.

For other electrical checks, `connector_candidate_references` still returns
only `U7` in the fault. Four focused REVIEW rules consume the source-bound
inventory report to localize the open `A7.1` `power_in`, `A7.2` `power_out`,
`A9.1`/`A9.2` directional, and `A9.3` passive contacts. Each carries the exact
footprint identity and current normalized-netlist digest; none infers an
interface role, pinout, or required connectivity. The connected `A8.1` input
control stays quiet. The separate complete-inventory control has no
footprint-only open-pin candidates. The embedded symbol definitions are minimal
tooling-authored shapes. No external or
proprietary project source is included.

The standard `Socket`, `Battery`, `Jumper`, and `Display` libraries remain
outside automatic connector identity and electrical heuristics. Exact sample
footprints from each family are present in both pinned KiCad images; their
library names alone do not establish an off-board interface. Coverage asks for
an exact project interface map or a reasoned `not_applicable` decision.

SHA-256 of the version-controlled schematic inputs:

- Fault: `749e0d839b09946c50b6c7d1d2c0dba1e83f6f7c39562f4c4e80d019ac1a1f83`
- Control: `699c7b137004141f156f03cdd1c5873313572b7038ba39c714e88d2f43fdce8c`

The acceptance lane exports both schematics twice using the digest-pinned
KiCad 10.0.0 and 10.0.5 images selected by the public template checkout. It
checks the reported version, presence of the referenced standard footprint
files, native symbol and footprint identities, normalized-netlist
repeatability, inventory candidates, connector-recognition boundary, and
coverage-report digests. The coverage report binds the normalized typed
netlist digest. Raw XML hashes may differ across versions or repeated exports
because KiCad includes timestamps.

The exact image pins used by the acceptance lane are:

- KiCad 10.0.0:
  `ghcr.io/kicad/kicad:10.0.0@sha256:9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3`
- KiCad 10.0.5:
  `ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c`

Both versions produce identical normalized netlists and coverage reports.
The fault inventory candidates are
`A7,A8,A9,BAT1,DS1,JP1,U7,U9` with status `UNDECLARED`; the footprint-only
open-power-input candidate is `A7.1`, and the open-power-output
candidate is `A7.2`. Both carry the exact
`Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical` evidence. The
connected `A8.1` pin produces no input candidate. The open directional signal
candidates are `A9.1`, `A9.2`, and `A9.3` (the latter under the passive-pin
rule), carrying the exact
`Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical` evidence. The
control inventory retains four explicit `NOT_APPLICABLE` entries and has
status `COMPLETE`; footprint-only open-pin heuristics stay quiet for these
families. The pytest lane records current source, netlist, and coverage hashes
and retains its Docker command receipt in the temporary acceptance checkout.
This lane does not run ERC or validate official symbol/footprint geometry,
electrical pinout, board copper, or manufacturing readiness. Reproduce with
`KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1` and `KICAD_TEMPLATE_ROOT` pointing to a
separate public KiCad template checkout.
