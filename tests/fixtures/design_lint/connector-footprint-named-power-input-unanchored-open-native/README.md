# Synthetic unanchored named power-input open

These tooling-owned fixtures exercise
`connector.footprint_named_power_input_open_outlier_unanchored`. Distinct
fitted connector symbols share the same value, footprint, complete pin
inventory, and native pin metadata. The fault assigns explicit `BIAS_IN`
`power_in` to one peer and leaves the matching peer open; the other contact is
assigned to separate exact nets, so the peer group has no common-net anchor.

The rule defaults to `off` because footprint similarity does not prove that two
connectors serve the same power domain. A project may select REVIEW or BLOCK
after reviewing its connector intent. The diagnostic does not declare the open
contact incorrect, require a connection, or establish PCB copper continuity.

The control connects the named power input on both aliases to one common net.

The schematic files are native-lane sources; their SHA-256 digests are
registered by the focused pytest lane and source-capture service.

- `fault.kicad_sch`: `a09fbafe17b08e7a5154b2a1d246029ebbf896b1fc6b5167fb7a1c726421c787`
- `control.kicad_sch`: `e75c24912d8871f94dc0daee8a291202ffbb398ef8c03b2a865168673be4c4f8`
