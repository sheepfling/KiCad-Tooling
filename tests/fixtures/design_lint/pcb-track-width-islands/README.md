# Synthetic PCB track-width island fixtures

These tooling-owned boards exercise the opt-in `pcb.track_width_island_review`
heuristic. `fault.kicad_pcb` has a 3.000 mm, 0.200 mm-wide run between two
0.400 mm-wide runs on one straight `DATA` chain. The project-authored test
threshold is 3,000 µm, so the inclusive boundary must prompt for review.

The controls keep the geometry on the same net and layer while changing one
relevant fact: `control-over-threshold.kicad_pcb` is 3.001 mm long,
`control-uniform.kicad_pcb` has no width change, and `control-branch.kicad_pcb`
adds a branch at the narrow run's endpoint. The analyzer should not traverse
that branch or turn it into a width-island finding.

The native lane captures the same sources twice using digest-pinned KiCad
10.0.0 and 10.0.5 images. Each route terminates at tooling-owned synthetic
through-hole pads from the local `Synthetic.pretty` fixture library. Native DRC
reports no violations or unconnected items for these cases; the narrow-width
fault is reported only by the opt-in heuristic. This comparison is limited to
these boards and these KiCad versions. No project, cohort board, or proprietary
source is stored here. The fixtures do not validate ampacity, impedance,
manufacturing quality, or field precision.
