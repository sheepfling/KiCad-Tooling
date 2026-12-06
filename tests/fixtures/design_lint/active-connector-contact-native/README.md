# Active connector contact fixtures

These minimal schematics are synthetic tooling regressions. The fault has one
assigned input `UART_RX` contact that is absent from project-authored pinout
coverage. The control leaves that contact open. Both include a named passive
`GND` contact, which remains with the return review.

The same pair is used by `connector.unreviewed_open_active_contact`: the open
source is its fault case and the assigned source is its control. This keeps
the native input identical while testing the complementary assigned/open
review predicates.

Each source is exported twice with the digest-pinned KiCad 10.0.0 and 10.0.5
images. A single connector keeps peer-assignment heuristics from producing the
fault finding. The review asks for a pinout disposition; it does not infer the
protocol or required net relationships, off-board wiring, or PCB continuity.
The schematics contain no product-project source or project-specific
requirements.

Source SHA-256 values are checked in the native fixture registry.
