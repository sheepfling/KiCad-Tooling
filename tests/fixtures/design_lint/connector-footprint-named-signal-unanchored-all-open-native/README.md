# Unanchored named-signal all-open connector fixtures

These tooling-owned synthetic schematics exercise the default-off review rule
`connector.footprint_named_signal_all_open_unanchored`. Two fitted connector
symbols have distinct native symbols but the same nonempty value, footprint,
complete two-pin inventory, and matching native pin metadata. Pin 1 is named
`UART_TX` and has native `output` type. The fault leaves both UART_TX contacts
open while pin 2 is separately assigned to `PORT_A` and `PORT_B`; there is no
common assigned-net anchor. No-connect markers document the intentionally open
synthetic contacts in the source.

The control assigns pin 1 to different nets (`UART_TX_A` and `UART_TX_B`) while
keeping pin 2 on separate `PORT_A` and `PORT_B` nets. It verifies that an
assigned named signal is not reported as all-open without an anchor.

This heuristic is a review clue only. Similar metadata does not prove that the
connectors serve equivalent interfaces or that the signal must connect. The
rule is disabled by default, supports project policy and exact-fingerprint
ignores, and does not establish PCB copper continuity or off-board wiring.
These fixtures contain no product board, project expectation, or cohort
source.

SHA-256 source digests:

- `fault.kicad_sch`: `78fcce5f0ff7e2cc9a322d72b6256ead96eb16a66972cf1ca8c05d85a10277db`
- `control.kicad_sch`: `e8dfaf25d258aa97b5879d46512562ff24a6b5ebc5c23b78a7b9c8f29bf7d4ed`
