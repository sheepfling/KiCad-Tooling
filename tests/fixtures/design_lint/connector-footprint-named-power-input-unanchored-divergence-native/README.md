# Unanchored named power-input divergence fixtures

These tooling-owned synthetic schematics exercise
`connector.footprint_named_power_input_assignment_divergence_unanchored`.
The fitted connector aliases have distinct native symbols, matching value and
footprint, complete pin inventories, and matching pin metadata. The fault
assigns the named `power_in` contact to two distinct non-voltage source-domain
labels, with the other contact also split so no common-net anchor exists. The
control assigns the power-input contact to one shared net.

The rule defaults to `off`. Similarity does not prove that input domains should
be joined. Positive-voltage and same-voltage label cases remain with their
more specific rules; this rule reviews cases those labels do not classify.
The evidence does not establish actual voltage, an electrical requirement,
PCB copper continuity, or off-board wiring.

The source files are exported by digest-pinned KiCad 10.0.0 and 10.0.5 native
fixture lanes.

- `fault.kicad_sch`: `f18520a209118b68e165c4847f13f9bfde1619ef87c5bf208a5ed477a7dd2811`
- `control.kicad_sch`: `a20e40cc502793962b5ac72df03e954a2aeb2f451a5378bb326ef0d3efd51552`
