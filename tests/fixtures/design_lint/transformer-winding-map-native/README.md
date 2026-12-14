# Project-mapped transformer winding fixtures

These minimal, tooling-owned sources exercise the project-authored winding map
for the exact synthetic identity `Synthetic:CustomTransformer`,
`SYNTH-TX-001`. They contain no manufacturer library symbol or external
project source.

`fault.kicad_sch` connects T1.1 (mapped primary) and T1.3 (mapped secondary)
to `CROSS_SIDE`, with the other two terminals on separate nets.
`control.kicad_sch` assigns all four mapped pins to distinct nets. Both
sources preserve the exact synthetic `PART_ID`, value, footprint, function
names, electrical types, and complete native pin inventory.

The map check reviews a shared cross-side net by default. It does not claim that
the sides must be isolated. A separate stale-map regression mutates the
synthetic native evidence and confirms that overlap evaluation is suppressed
until the exact identity and pin map match again.

The native fixture lane exports each source twice with digest-pinned KiCad
10.0.0 and 10.0.5 images, checks ERC and normalized-netlist repeatability, then
compares the mapped fault and control reports. These checks do not establish
transformer ratings, insulation suitability, physical connectivity, or PCB
copper continuity.

Focused native selection:

```sh
KICAD_RUN_NATIVE_TRANSFORMER_WINDING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_transformer_winding_native_fixture_lane.py \
  -m 'design_lint and component_lint and native_kicad and (design_lint_rule(rule_id="component.transformer_winding_map_mismatch") or design_lint_rule(rule_id="component.mapped_transformer_winding_groups_share_net"))'
```
