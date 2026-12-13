# Synthetic unanchored named power-output open

These tooling-owned fixtures exercise
`connector.footprint_named_power_output_open_outlier_unanchored`. Distinct
fitted connector symbols share the same value, footprint, complete pin
inventory, and native pin metadata. The fault assigns explicit `BIAS_OUT`
`power_out` to one peer and leaves the matching peer open; the other contact is
assigned to separate exact nets, so the peer group has no common-net anchor.

The rule defaults to `off` because footprint similarity does not prove that two
connectors serve the same power domain. A project may select REVIEW or BLOCK
after reviewing its connector intent. The diagnostic does not declare the open
contact incorrect, require a connection, or establish PCB copper continuity.

The control connects the named power output on both aliases to one common net.

The schematic files are native-lane sources; their SHA-256 digests are
registered by the focused pytest lane and source-capture service.

- `fault.kicad_sch`: `e60b9180d601a04562b720794274969d2a6c19b19c50f1742d9516d7aebe9cfd`
- `control.kicad_sch`: `1f99a9258ece5d5c124da5a751e01157ceaf9d84d2e7db3f8d056d6209bb06b5`
