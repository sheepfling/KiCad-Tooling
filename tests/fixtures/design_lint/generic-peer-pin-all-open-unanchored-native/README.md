# Synthetic unanchored all-open connector peer pins

This tooling-owned fixture exercises
`connector.generic_peer_pin_all_open_unanchored`. Both schematics contain two
instances of one synthetic connector symbol. Pin 1 is assigned to different
nets (`PORT_A` and `PORT_B`), so there is no common-net anchor. The generic
passive pin 2 is open on both peers in the fault. The control connects pin 2
on both peers to `GND`.

The finding is default-off. It asks a reviewer whether the identical open
contacts are intentional or should be connected. It does not infer that pin 2
is ground, require the separate pin 1 nets to join, or prove PCB continuity.
Exact KiCad 10.0.0 and 10.0.5 Docker runs repeat netlist and ERC exports and
verify the native net assignments. The fault marks both open contacts
`no_connect` so ERC stays clear; the heuristic still asks for review because
the native netlist cannot distinguish an intentional mark from a forgotten
connection.

| Schematic           | J1/J2 pin 1         | J1/J2 pin 2 | Expected lint result          |
| ------------------- | ------------------- | ----------- | ----------------------------- |
| `fault.kicad_sch`   | `PORT_A` / `PORT_B` | both open   | REVIEW prompt when enabled    |
| `control.kicad_sch` | `PORT_A` / `PORT_B` | both `GND`  | no unanchored all-open prompt |

## Source hashes

| Source              | SHA-256                                                            |
| ------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | `c047c29330010964bebfd5a5ad4182971d0fff0314c96467eb7fb4bf9c4c5973` |
| `control.kicad_sch` | `6660f5f747291fcfb0684cf0228b65b5ec39f1c018f0f66ed9b2470383d10b67` |

Generated receipts remain under ignored `build/ci/` directories.
