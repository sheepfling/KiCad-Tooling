# Synthetic unanchored named power-input open

These tooling-owned fixtures exercise
`connector.footprint_named_power_input_open_outlier_unanchored`. Distinct
fitted connector symbols share the same value, footprint, complete pin
inventory, and native pin metadata. The fault assigns explicit `BIAS_IN`
`power_in` to one peer and leaves the matching peer open; the other contact is
assigned to separate exact nets, so the peer group has no common-net anchor.

The rule defaults to `REVIEW` because footprint similarity does not prove that
two connectors serve the same power domain. A project may suppress the prompt,
promote it to BLOCK, or ignore an exact reviewed finding. The diagnostic does
not declare the open contact incorrect, require a connection, or establish PCB
copper continuity.

The control connects the named power input on both aliases to one common net.

The three-peer fault connects the named power-input pins on J1 and J2 to the
same exact net while leaving J3's matching pin open. Each peer's second pin is
on a separate net, so the comparison has no common anchor. Its control connects
all three named power-input pins to one net. These cases check whether one
missing connector power pin remains visible in a larger peer group; they do
not imply that real ports should share a supply.

The schematic files are native-lane sources; their SHA-256 digests are
registered by the focused pytest lane and source-capture service.

- `fault.kicad_sch`: `a09fbafe17b08e7a5154b2a1d246029ebbf896b1fc6b5167fb7a1c726421c787`
- `control.kicad_sch`: `e75c24912d8871f94dc0daee8a291202ffbb398ef8c03b2a865168673be4c4f8`
- `three-peer-fault.kicad_sch`: `e5e300d63fafad716f622d7cc22be213a8a9548a952732418f9d04a65a2d0ec6`
- `three-peer-control.kicad_sch`: `39039a0474fab7d248e043dc1f5961164b5e8994d67a8ec073dfefcf2fe2ac7b`
