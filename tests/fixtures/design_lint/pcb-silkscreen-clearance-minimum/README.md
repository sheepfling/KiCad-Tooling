# Silkscreen clearance rule fixture

This tooling-owned synthetic PCB has one SMD pad and a front-silkscreen line
with a measured 0.075 mm gap to the pad mask. Its project file sets
`min_silk_clearance` to 2.0 mm, but that board-level setting alone does not
produce the pad-to-mask `silk_over_copper` finding. The custom `.kicad_dru`
`silk_clearance` constraint does: 0.2 mm reports the gap, the exact 0.075 mm
boundary is accepted, and 0.05 mm is weaker than the measured gap and stays
quiet. Digest-pinned KiCad 10.0.0 and 10.0.5 are the validated native scope.

The lint compares a project-authored clearance minimum with one named,
unconditional, error-severity custom rule. It reports incomplete coverage
when the rule is absent, conditional, weak, ignored, ambiguous, or subject
to a later silk-clearance rule. It does not infer a manufacturing limit,
prove the actual gap of a project board, or grant fabrication approval.

| File                        | SHA-256                                                            |
| --------------------------- | ------------------------------------------------------------------ |
| `board.kicad_pcb`           | `c1663ce4f5f1f065ff39dbae74aea2456e26ccd93f56a36c66c858b33a1d5bc9` |
| `board.kicad_pro`           | `a7fbab7f11f4d83230aeb93af349fd886a20c519943067721fee94bcea38b324` |
| `fault.kicad_dru`           | `e29039a18b7fe1ec4283a4ea0262d679ccdeaaa94b466717472a4cbaa7a0080c` |
| `boundary.kicad_dru`        | `f536a27ede26d24df569504bc7d79fb55f9bd3701d386a8a906d41ca3159c892` |
| `enforced.kicad_dru`        | `b87d9b977e31b53c2b496e0db4c651e2641563ca6c50c5ae39657d4d5cc35675` |
| `weaker.kicad_dru`          | `889bcb49c0808e756e137ac96b7b5aa9156cf08052957bbb2a0e4d7e5bcbd0ae` |
| `native-boundary.kicad_dru` | `cee111cba7bc89be30a74393414cd070803afbbed1bdc5f8f316a35c9bfe8c4a` |
