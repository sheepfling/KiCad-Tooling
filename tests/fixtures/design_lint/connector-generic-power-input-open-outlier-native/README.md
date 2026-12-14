# Generic power-input partial-open peer fixture

This synthetic pair checks the review cue for a generic native `power_in`
contact assigned on one exact-part connector peer and left open on another.
The two connector symbol aliases share a synthetic `PART_ID`, value, footprint,
and complete matching pin metadata. Pin 2 is a common `SIGNAL` anchor; pin 1
is generic `Pin_1` with native `power_in` type.

`fault.kicad_sch` assigns J1 pin 1 to `VBUS` and leaves J2 pin 1 open.
`control.kicad_sch` assigns both pin 1 contacts to the same net. The default-off
REVIEW cue reports only the peer difference. It does not establish that the
open pin is required, should connect to `VBUS`, or that peer nets must match.

These sources were derived only from a tooling-owned synthetic fixture; they
contain no product design data.

SHA-256:

- `fault.kicad_sch`: `85fca1e7a5b8ea15db853c209a8b10f719c751547a9546605cd21c63a3230cc0`
- `control.kicad_sch`: `e1b1f4921f434ab832abee01546842864545a495bb9a699043e655e95abf5ad0`
