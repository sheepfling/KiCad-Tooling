# Unanchored partial-open connector power-input fixtures

These synthetic schematics use two distinct connector symbols with the same
synthetic `PART_ID`, value, footprint, complete pin inventory, and matching
native pin metadata. The generic `power_in` target is assigned to `VBUS` on J1
and left open on J2. The other pin is open on both peers, so no exact common-net
anchor is available.

The control assigns both target contacts to `VBUS` and also has no anchor. The
opt-in default-off REVIEW cue adds grouped peer context to the existing per-pin
open-power review. It does not establish that the contacts should be connected
or that the open contact should use `VBUS`.

The sources were derived from a tooling-owned synthetic connector fixture by
removing its shared signal anchor. They contain no customer or proprietary
project data and are not for manufacture.

SHA-256:

- `fault.kicad_sch`: `dcce28611aff9986d3dfcda3bb8dbac6af77ee83efbd1d0c36a13e901995ad44`
- `control.kicad_sch`: `fc9f6eb1a0258a1ea5d46c257f4f9d57bf6074a889eaddd42432015de7a86571`
