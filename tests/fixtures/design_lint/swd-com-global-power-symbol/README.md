# Synthetic SWD COM power-symbol fixture

These tooling-authored schematics isolate source-context handling for
`bus.swd_signal_on_named_rail`. Both assign `U1.1` (`SYS_JTMS-SWDIO`) to a
local `COM` label and keep the other SWD functions on neutral signal nets.

| Source              | Purpose                                                                           | SHA-256                                                            |
| ------------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | Adds a placed global power symbol with exact value `COM`; request REVIEW.         | `7347af8a2a7d73a8bd0ac0315d1ae84b8cf1ed19917d21c199d5ed29fcb4516d` |
| `control.kicad_sch` | Keeps the same bare local `COM` label without a placed global symbol; stay quiet. | `184a6f42d5d6806b5a6c402c3a2579688561268ccb5f93729d65dc7d43cad736` |

The native lane repeats netlist and ERC exports with digest-pinned KiCad
10.0.0 and 10.0.5 images. It checks unchanged net assignments, zero active
ERC errors, repeatable normalized netlists, and REVIEW only for the
global-symbol fault. A separate CLI/MCP parity test checks the same
source-bound request through project inspection.

The global `COM` symbol is only a name clue. It does not establish board
ground, net potential, required SWD connectivity, PCB copper, physical
continuity, or a defect. A bare `COM` label stays unclassified without the
exact placed global symbol.
