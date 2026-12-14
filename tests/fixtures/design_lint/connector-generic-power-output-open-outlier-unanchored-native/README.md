# Unanchored partial-open connector power-output fixtures

These synthetic schematics use two distinct connector symbols with the same
synthetic `PART_ID`, value, footprint, complete pin inventory, and matching
native pin metadata. The generic `power_out` target is assigned to `VBUS` on J1
and left open on J2. The other pin is open on both peers, so no exact common-net
anchor is available.

The control assigns both target contacts to `VBUS` and also has no anchor. The
default-off review cue adds grouped peer context to the existing per-pin
open-power review. It does not establish that the contacts should be connected
or that the open contact should use `VBUS`.

The sources were derived from a tooling-owned synthetic unanchored power-input
fixture by changing the native target electrical type and synthetic identity.
They contain no customer or proprietary project data and are not for
manufacture.

SHA-256:

- `fault.kicad_sch`: `f4de123fc1bb473fa902e4dda606fa65874896dc1c1a643791bedb5831ec854c`
- `control.kicad_sch`: `d0d42adbb57bcbd914df4e6dedb371757a5216ba14bf8120e90ce9f7553479d6`
