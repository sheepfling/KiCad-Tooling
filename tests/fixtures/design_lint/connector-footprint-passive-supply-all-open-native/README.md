# Footprint-alias passive supply all-open fixture

These tooling-owned synthetic schematics exercise
`connector.footprint_passive_supply_all_open`. Distinct connector symbols
share the same value, footprint, complete two-pin inventory, and matching
native pin metadata. Pin 1 is the passive named supply `VCC`; it is open on
both peers in the fault and assigned to one shared net in the control. Pin 2
provides a common assigned anchor in both sources.

The rule defaults off and asks for review only when enabled. An unused or
isolated supply contact may be intentional; this fixture does not establish a
required connection.

SHA-256 source digests:

- `fault.kicad_sch`: `83f5f72210a9f16bc986182a8d70a3dccf1081a49fcbed48e93d3cf2edebb171`
- `control.kicad_sch`: `79c90884c2aa9cca526dd8b13c20e906d2800f94d61d9c19b7996d1d43f318ed`
