# Passive connector contact fixtures

These minimal schematics are synthetic tooling regressions. The fault has one
assigned passive `UART_TX` contact that is absent from project-authored pinout
coverage. The control leaves that contact open. Both include one named passive
`GND` contact so the fixture also confirms that the passive-return rule retains
its own category.

Each source is exported twice with the digest-pinned KiCad 10.0.0 and 10.0.5
images. A single connector keeps peer-assignment heuristics from producing the
fault finding. The review asks for a pinout disposition; it does not infer a
required net or prove board-level continuity. The schematics contain no
product-project source or project-specific requirements.

Source SHA-256 values are checked in the native fixture registry.

For `connector.unreviewed_open_passive_contact`, the pair is reused with the
roles reversed: the open source is the review fault, and the assigned source
is the valid control. The underlying schematic files remain the same synthetic
fixtures; no proprietary project source or project-authored expectation is
added.
