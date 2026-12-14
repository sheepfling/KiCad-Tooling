# Generic power-output partial-open peer fixture

This synthetic pair exercises an opt-in review cue for a generic native
`power_out` contact assigned on some exact-part connector peers and left open
on another. The two symbols share a synthetic `PART_ID`, value, footprint,
complete pin inventory, and matching function and electrical-type metadata.
Pin 1 is generic `Pin_1` with native `power_out` type; pin 2 is a common
`SIGNAL` anchor.

`fault.kicad_sch` assigns J1 pin 1 to `VBUS` and leaves J2 pin 1 open.
`control.kicad_sch` assigns pin 1 on both peers to `+3V3`. The default-off
REVIEW cue reports only the peer difference. It does not establish that the
open contact is required or should use `VBUS`.

These sources are synthetic tooling fixtures and contain no product design
data.

SHA-256:

- `fault.kicad_sch`: `bde544e319a83fa1578cc3d113b009046a104bd40ee42b5a8b5fe6b8cb7389a2`
- `control.kicad_sch`: `c85fbeaa38e2be1c5fa9a74c6b468ea814cda0aa4dd52e25a7ee1b9718f1e687`
