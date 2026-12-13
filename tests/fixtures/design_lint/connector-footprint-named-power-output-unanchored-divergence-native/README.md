# Unanchored named power-output divergence fixtures

These tooling-owned synthetic schematics exercise
`connector.footprint_named_power_output_assignment_divergence_unanchored`.
The fitted connector aliases have distinct native symbols, matching value and
footprint, complete pin inventories, and matching pin metadata. The fault
assigns the named `power_out` contact to different nets and assigns the other
contact to different nets as well, so no shared-net anchor exists. The control
keeps the power-output contact common across peers.

The heuristic defaults to `off`. A project may explicitly select REVIEW or
BLOCK after reviewing its connector intent. Similarity does not prove that
outputs should be joined, and schematic assignments do not establish PCB
copper continuity or off-board wiring.

The source files are exported by digest-pinned KiCad 10.0.0 and 10.0.5 native
fixture lanes.

- `fault.kicad_sch`: `859394f0d40aeb1cf8e7d828e03cea18add842512c0bf406bf34dceae7162b09`
- `control.kicad_sch`: `bc781c0a01a5ece7046030da9ab7ee85b873f1fb9c6416e5b6ae0c496a3b8c8a`
