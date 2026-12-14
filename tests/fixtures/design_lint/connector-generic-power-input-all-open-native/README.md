# Generic power-input peer regression fixture

This synthetic pair isolates a connector-lint gap. Two distinct connector
symbols share a synthetic `PART_ID`, value, footprint, and complete pin
inventory. Pin 1 is an unassigned generic `Pin_1` with native `power_in` type;
pin 2 is a passive `Pin_2` on one common `SIGNAL` net.

`fault.kicad_sch` leaves the generic power-input pin open on both peers.
`control.kicad_sch` assigns both power-input pins to the same synthetic net.
The opt-in review asks a project owner to compare the symbol with an approved
pinout. It does not infer the required net or assume the pin must be connected.

The sources were derived only from an existing tooling-owned synthetic
connector fixture. They contain no product design data.

SHA-256:

- `control.kicad_sch`: `304c4ca02a857de475e5ac79d7264b4291558a98b737eca8d372b867d109067d`
- `fault.kicad_sch`: `1e113612679f03773217d2156a2a6788742767f1fa493f6f73c9ae9cdb385d98`
