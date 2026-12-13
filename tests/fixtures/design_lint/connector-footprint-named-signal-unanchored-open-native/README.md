# Unanchored named-signal partial-open connector fixtures

These tooling-owned synthetic schematics exercise
`connector.footprint_named_signal_open_outlier_unanchored`. Two fitted connector
symbols have distinct native symbols but the same value, footprint, complete
two-pin inventory, and matching native pin metadata. Pin 1 is an explicit
`UART_TX` output. In the fault, J1.1 is assigned to `UART_TX_A` while J2.1 is
open; pin 2 is assigned to separate `PORT_A` and `PORT_B` nets, leaving no
common-net anchor. The control assigns pin 1 on both peers to the same
`UART_TX` net and pin 2 to one common `PORT_COMMON` net.

This is a default-off review clue. Peer similarity does not establish shared
interface intent or a required connection. The rule does not prove copper
continuity or off-board wiring. Fixtures contain no customer or project board
sources.

SHA-256 source digests:

- `fault.kicad_sch`: `d7d47a34e0ac43b0eee033b7e58e6e4ea07270a2b0aaec2e383fb27082f6d27d`
- `control.kicad_sch`: `d9dfc57cf9047ea185d145c7e019f69d424843ea5b382c42feeffbe7f1667d26`
