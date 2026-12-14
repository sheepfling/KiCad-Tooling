# Synthetic unanchored connector power-output fixtures

These tooling-owned schematics use two distinct synthetic native symbols with
matching `PART_ID`, value, footprint, pin inventory, and per-pin metadata. The
fault leaves the generic `power_out` pin open on both peers and assigns the
other pin to a different local net on each peer, so there is no exact shared
net anchor. The control connects the target pins while keeping the other pins
separate.

The fixture tests native KiCad export and the opt-in heuristic only. It does
not establish intended connector pinout, physical identity, schematic intent,
PCB copper continuity, off-board wiring, assembly, or manufacturing readiness.
These schematics are synthetic and contain no customer or proprietary project
source.
