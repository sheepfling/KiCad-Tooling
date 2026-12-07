# Synthetic JTAG COM power-symbol fixture

These tooling-authored schematics isolate source-context handling for
`bus.jtag_signal_on_named_rail`. Both assign `U1.1` (`JTAG_TCK`) to a local
`COM` label and keep the other JTAG functions on their own signal nets.

| Source              | Purpose                                                                           | SHA-256                                                            |
| ------------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | Adds a placed global power symbol with exact value `COM`; request REVIEW.         | `5edf03828fc9421205d7b7d6eb1fd37fd2b2287b4416ec12505f415153d36bf0` |
| `control.kicad_sch` | Keeps the same bare local `COM` label without a placed global symbol; stay quiet. | `0cde62e184714957ba4a7ebd81ac0e46240a00e66a58e31bcba9dd11287e4310` |

The native lane repeats netlist and ERC exports with digest-pinned KiCad
10.0.0 and 10.0.5 images. It checks unchanged net assignments, zero active
ERC errors, repeatable normalized netlists, and REVIEW only for the
global-symbol fault. A separate CLI/MCP parity test checks the same
source-bound request through project inspection.

The global `COM` symbol is only a name clue. It does not establish board
ground, net potential, required JTAG connectivity, PCB copper, physical
continuity, or a defect. A bare `COM` label stays unclassified without the
exact placed global symbol.
