# Synthetic I3C COM power-symbol fixture

These tooling-authored schematics isolate the source-context requirement for
`bus.i3c_signal_on_named_rail`. Both assign `U1.1` (`I3C1_SDA`) to the same
local `COM` label and keep `U1.2` (`I3C1_SCL`) on `I3C1_SCL_BUS`.

| Source              | Purpose                                                                           | SHA-256                                                            |
| ------------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | Adds a placed global power symbol with exact value `COM`; request REVIEW.         | `801eddacb6dd5df4bf7d1ae48928724d8df5c48fd06b0e45eb5c69daf6841b6c` |
| `control.kicad_sch` | Keeps the same bare local `COM` label without a placed global symbol; stay quiet. | `b53ad5804ab4b95c19dd26fb8d4883d3d58deed50ffe8060927f896d706ca165` |

The native lane repeats netlist and ERC exports with digest-pinned KiCad
10.0.0 and 10.0.5 images. It checks unchanged net assignments, zero active
ERC errors, repeatable normalized netlists, and REVIEW only for the
global-symbol fault. A separate CLI/MCP parity test checks the same
source-bound request through project inspection.

The global `COM` symbol is only a name clue. It does not establish that the
net is board ground, prove net potential, require any I3C relationship, verify
PCB copper or physical continuity, or prove a defect. Bare `COM`, `com`,
`COM1`, and `I3C_COM` remain unclassified without the exact placed global
symbol.
