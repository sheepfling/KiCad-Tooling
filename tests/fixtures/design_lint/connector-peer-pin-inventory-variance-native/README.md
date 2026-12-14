# Synthetic exact-part connector pin inventory variance

`fault.kicad_sch` contains two fitted native connector symbols with the same
synthetic `PART_ID`, value, and footprint. J1 exposes and assigns pin 2; J2's
distinct symbol omits pin 2. This fixture demonstrates a symbol inventory
difference only. It does not assert that the part identity or a connection is
correct.

The valid control reuses the unchanged synthetic matching-inventory source from
`connector-peer-pin-metadata-open-without-anchor-native/control.kicad_sch`.
Both inputs contain synthetic data and are digest-pinned by the tooling.
